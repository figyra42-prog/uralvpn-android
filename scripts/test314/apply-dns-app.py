"""App-side DNS integration must run even when native libraries come from cache."""
import pathlib, sys
r=pathlib.Path(sys.argv[1])
app=r/'V2rayNG'
sources=app/'app/src/main/java/com/v2ray/ang'
if not (sources/'handler/UralDirectDns.kt').exists():
    script=(r/'release/uralvpn-direct-dns.py').read_text()
    helper=script[script.index('def edit('):script.index('d = core /')]
    application=script[script.index('app_sources ='):]
    exec(compile(helper+application, 'uralvpn-direct-dns-app', 'exec'), {'app':app})
assert 'onDirectProfileDnsChange' in (sources/'ui/routing/UralRoutingActivity.kt').read_text()
assert 'Libv2ray.setUralProfileDns' in (sources/'core/CoreServiceManager.kt').read_text()
assert 'ural_direct_profile_dns' in (sources/'handler/UralDirectDns.kt').read_text()
print('DNS switch and daemon integration present regardless of native cache hit')
