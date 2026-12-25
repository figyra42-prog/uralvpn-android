"""Observe standard resolver/connect events without changing dial policy."""
import pathlib,sys
p=pathlib.Path(sys.argv[1])/'transport/internet/system_dialer.go'
s=p.read_text();a='\t"runtime"\n';assert s.count(a)==1
s=s.replace(a,'\t"runtime"\n\t"net/http/httptrace"\n')
a='\treturn dialer.DialContext(ctx, dest.Network.SystemString(), dest.NetAddr())';assert s.count(a)==1
b='''    started := time.Now()
    traceContext := ctx
    ctx = httptrace.WithClientTrace(ctx, &httptrace.ClientTrace{
        DNSStart: func(info httptrace.DNSStartInfo) {
            errors.LogDebug(traceContext, "URAL_DIAL phase=dns_start elapsed_ms=", time.Since(started).Milliseconds(), " host=", info.Host)
        },
        DNSDone: func(info httptrace.DNSDoneInfo) {
            errors.LogDebug(traceContext, "URAL_DIAL phase=dns_done elapsed_ms=", time.Since(started).Milliseconds(), " addresses=", info.Addrs, " err=", info.Err)
        },
        ConnectStart: func(network, addr string) {
            errors.LogDebug(traceContext, "URAL_DIAL phase=connect_start elapsed_ms=", time.Since(started).Milliseconds(), " network=", network, " address=", addr)
        },
        ConnectDone: func(network, addr string, err error) {
            errors.LogDebug(traceContext, "URAL_DIAL phase=connect_done elapsed_ms=", time.Since(started).Milliseconds(), " network=", network, " address=", addr, " err=", err)
        },
    })
    conn, err := dialer.DialContext(ctx, dest.Network.SystemString(), dest.NetAddr())
    errors.LogDebug(traceContext, "URAL_DIAL phase=done elapsed_ms=", time.Since(started).Milliseconds(), " err=", err)
    return conn, err'''
p.write_text(s.replace(a,b))
print('STANDARD_DIAL_OBSERVATION_APPLIED')
