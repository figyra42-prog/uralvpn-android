"""Apply after instance-DNS isolation to the pinned Xray source."""
import pathlib,sys
r=pathlib.Path(sys.argv[1]); binding=pathlib.Path(sys.argv[2])
def change(path,old,new):
 p=r/path;s=p.read_text()
 if s.count(old)!=1: raise SystemExit('Pinned source changed: '+path)
 p.write_text(s.replace(old,new,1))
d=r/'common/uralhealth';d.mkdir(exist_ok=True)
(d/'health.go').write_text('''package uralhealth
import (
 "context"
 "sync/atomic"
 "github.com/xtls/xray-core/common"
 "github.com/xtls/xray-core/common/buf"
)
type Counters struct { Tried atomic.Int64; Answered atomic.Int64; Downlink atomic.Int64 }
type key struct{}
func WithCounters(ctx context.Context, c *Counters) context.Context { return context.WithValue(ctx,key{},c) }
func Track(ctx context.Context, w buf.Writer) buf.Writer {
 c,_:=ctx.Value(key{}).(*Counters)
 if c==nil { return w }
 c.Tried.Add(1)
 return &writer{Writer:w,c:c}
}
type writer struct { buf.Writer; c *Counters; answered atomic.Bool }
func (w *writer) Close() error { return common.Close(w.Writer) }
func (w *writer) Interrupt() { _ = common.Interrupt(w.Writer) }
func (w *writer) OriginalWriter() buf.Writer { return w.Writer }
func (w *writer) WriteMultiBuffer(mb buf.MultiBuffer) error {
 n:=int64(mb.Len())
 err:=w.Writer.WriteMultiBuffer(mb)
 if err==nil && n>0 {
  w.c.Downlink.Add(n)
  if w.answered.CompareAndSwap(false,true) { w.c.Answered.Add(1) }
 }
 return err
}
''')
(d/'health_test.go').write_text('''package uralhealth
import (
 "context"
 "errors"
 "testing"
 "github.com/xtls/xray-core/common/buf"
)
type sink struct { fail bool }
func (s sink) WriteMultiBuffer(m buf.MultiBuffer) error { buf.ReleaseMulti(m); if s.fail {return errors.New("closed")};return nil }
func TestOnlyDeliveredPayloadCounts(t *testing.T) {
 var a,b Counters
 w:=Track(WithCounters(context.Background(),&a),sink{})
 for i:=0;i<2;i++ {if err:=w.WriteMultiBuffer(buf.MultiBuffer{buf.FromBytes([]byte("ok"))});err!=nil {t.Fatal(err)}}
 if a.Tried.Load()!=1 || a.Answered.Load()!=1 || a.Downlink.Load()!=4 {t.Fatal("wrong counters")}
 if b.Tried.Load()!=0 {t.Fatal("instance isolation")}
 f:=Track(WithCounters(context.Background(),&b),sink{true})
 _=f.WriteMultiBuffer(buf.MultiBuffer{buf.FromBytes([]byte("no"))})
 if b.Tried.Load()!=1 || b.Answered.Load()!=0 || b.Downlink.Load()!=0 {t.Fatal("failed response counted")}
}
func TestAbsentContextDoesNotWrap(t *testing.T) { s:=sink{};if Track(context.Background(),s)!=s {t.Fatal("unexpected tracking")} }
''')
change('core/xray.go','type Instance struct {','type Instance struct {\n uralHealth uralhealth.Counters')
change('core/xray.go','"context"','"context"\n "github.com/xtls/xray-core/common/uralhealth"')
p=r/'core/xray.go';p.write_text(p.read_text()+'''\n// UralProxyHealth reads per-instance counters without consuming traffic statistics.
func (server *Instance) UralProxyHealth() (int64,int64,int64) { return server.uralHealth.Tried.Load(),server.uralHealth.Answered.Load(),server.uralHealth.Downlink.Load() }
''')
change('core/context.go','"context"','"context"\n "github.com/xtls/xray-core/common/uralhealth"')
change('core/context.go','\tif v != nil {\n\t\tctx = internet.ContextWithSystemClients', '\tif v != nil {\n        ctx = uralhealth.WithCounters(ctx, &v.uralHealth)\n\t\tctx = internet.ContextWithSystemClients')
change('app/proxyman/outbound/handler.go','"context"','"context"\n "github.com/xtls/xray-core/common/uralhealth"')
change('proxy/proxy.go','\t\t\tstatWriter, _ := writer.(*dispatcher.SizeStatWriter)', '''            statTarget := writer
            if wrapped, ok := writer.(interface { OriginalWriter() buf.Writer }); ok {
                statTarget = wrapped.OriginalWriter()
            }
\t\t\tstatWriter, _ := statTarget.(*dispatcher.SizeStatWriter)''')
change('app/proxyman/outbound/handler.go','\toutbounds := session.OutboundsFromContext(ctx)\n\tob := outbounds[len(outbounds)-1]\n\tcontent := session.ContentFromContext(ctx)', '''\toutbounds := session.OutboundsFromContext(ctx)
\tob := outbounds[len(outbounds)-1]
    // Count returned application payload, excluding direct traffic, internal DNS
    // and observatory probes. Temporary cores own independent counters.
    if inbound:=session.InboundFromContext(ctx); inbound!=nil && h.proxyConfig!=nil &&
        (inbound.Tag=="tun" || inbound.Tag=="socks" || inbound.Tag=="http") && ob.Target.Port!=53 {
        switch string(h.proxyConfig.ProtoReflect().Descriptor().FullName()) {
        case "xray.proxy.freedom.Config", "xray.proxy.blackhole.Config", "xray.proxy.dns.Config", "xray.proxy.loopback.Config":
        default: link.Writer=uralhealth.Track(ctx,link.Writer)
        }
    }
\tcontent := session.ContentFromContext(ctx)''')
(binding/'ural_health311.go').write_text('''package libv2ray
import "fmt"
func (x *CoreController) QueryUralProxyHealth() string {
 x.coreMutex.Lock();defer x.coreMutex.Unlock()
 if x.coreInstance==nil {return ""}
 a,b,c:=x.coreInstance.UralProxyHealth()
 return fmt.Sprintf("%p,%d,%d,%d",x.coreInstance,a,b,c)
}
''')
# Only reserved rule-location candidates use ordered failover; ordinary leastPing is unchanged.
change('app/router/strategy_leastping.go','\t\tstatus := result.Status\n', '''\t\tstatus := result.Status
        if tag, reserved:=uralPriorityPick(strings,status); reserved { return tag }
''')
(r/'app/router/ural_priority311.go').write_text('''package router
import (
 "sort"
 "strings"
 "github.com/xtls/xray-core/app/observatory"
)
func uralPriorityPick(tags []string, status []*observatory.OutboundStatus) (string,bool) {
 if len(tags)==0 {return "",false}
 for _,t:=range tags {if !strings.HasPrefix(t,"ural_rule_") {return "",false}}
 candidates:=append([]string(nil),tags...);sort.Strings(candidates)
 for _,tag:=range candidates {for _,s:=range status {if s.OutboundTag==tag && s.Alive {return tag,true}}}
 return "",true
}
''')
(r/'app/router/ural_priority311_test.go').write_text('''package router
import (
 "testing"
 "github.com/xtls/xray-core/app/observatory"
)
func TestUralPriorityFailover(t *testing.T) {
 tags:=[]string{"ural_rule_000_001","ural_rule_000_000"}
 status:=[]*observatory.OutboundStatus{{OutboundTag:tags[0],Alive:true,Delay:1},{OutboundTag:tags[1],Alive:true,Delay:999}}
 if got,ok:=uralPriorityPick(tags,status);!ok || got!=tags[1] {t.Fatal("primary lost to lower latency reserve")}
 status[1].Alive=false
 if got,_:=uralPriorityPick(tags,status);got!=tags[0] {t.Fatal("reserve not selected")}
 status[0].Alive=false
 if got,_:=uralPriorityPick(tags,status);got!="" {t.Fatal("dead candidate selected")}
 if got,_:=uralPriorityPick(tags,nil);got!="" {t.Fatal("unobserved candidate selected")}
 if _,ok:=uralPriorityPick([]string{"proxy"},status);ok {t.Fatal("ordinary balancing changed")}
}
''')
print('Native health and ordered rule failover applied')
