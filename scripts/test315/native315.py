"""Preserve Android socket identity through FakeDNS and sniffing in the pinned core."""
import pathlib,sys
r=pathlib.Path(sys.argv[1]);here=pathlib.Path(__file__).parent
p=r/'app/router/condition.go';s=p.read_text()
old='''	// do not use resolved IP because Android process lookup needs original dst ip
	resolvableContext, ok := ctx.(*dns.ResolvableContext)
	if ok && len(resolvableContext.Context.GetTargetIPs()) > 0 {
		dstIP = resolvableContext.Context.GetTargetIPs()[0].String()
		dstPort = uint16(resolvableContext.Context.GetTargetPort())
	} else if len(ctx.GetTargetIPs()) > 0 {
		dstIP = ctx.GetTargetIPs()[0].String()
		dstPort = uint16(ctx.GetTargetPort())
	}'''
new='''	// Android must look up the original socket tuple, including a FakeDNS IP.
	// Other OS implementations retain their existing destination lookup.
	if runtime.GOOS == "android" {
		dstIP, dstPort = uralAndroidProcessDestination(ctx)
	}
	if dstIP == "" {
		// Fallback for non-session contexts or a proxy request without an IP tuple.
		resolvableContext, ok := ctx.(*dns.ResolvableContext)
		if ok && len(resolvableContext.Context.GetTargetIPs()) > 0 {
			dstIP = resolvableContext.Context.GetTargetIPs()[0].String()
			dstPort = uint16(resolvableContext.Context.GetTargetPort())
		} else if len(ctx.GetTargetIPs()) > 0 {
			dstIP = ctx.GetTargetIPs()[0].String()
			dstPort = uint16(ctx.GetTargetPort())
		}
	}'''
assert s.count(old)==1,'Pinned process matcher changed'
p.write_text(s.replace(old,new,1))
for name in ['ural_android_process315.go','ural_android_process315_test.go']:
    (r/'app/router'/name).write_text((here/name).read_text())
print('TEST315_ANDROID_ORIGINAL_SOCKET_IDENTITY_APPLIED')
