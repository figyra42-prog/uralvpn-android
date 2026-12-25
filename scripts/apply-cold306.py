import pathlib,sys
r=pathlib.Path(sys.argv[1])
p=r/'V2rayNG/app/src/main/AndroidManifest.xml';s=p.read_text();needle='</application>';assert s.count(needle)==1
s=s.replace(needle,'<activity android:name=".ui.main.UralColdCheckActivity" android:exported="false" />'+needle);p.write_text(s)
p=r/'V2rayNG/app/src/main/java/com/v2ray/ang/ui/main/UralServiceCheckActivity.kt';s=p.read_text();needle='        val state by viewModel.state.collectAsStateWithLifecycle()';assert s.count(needle)==1
s=s.replace(needle,needle+'\n        val diagnosticContext = androidx.compose.ui.platform.LocalContext.current')
needle='            onRetry = viewModel::check,';assert s.count(needle)==1
s=s.replace(needle,needle+'\n            onDiagnostic = { diagnosticContext.startActivity(android.content.Intent(diagnosticContext, UralColdCheckActivity::class.java)) },')
needle='    onRetry: () -> Unit,';assert s.count(needle)==1;s=s.replace(needle,needle+'\n    onDiagnostic: () -> Unit,')
needle='            item(key = "intro") {';assert s.count(needle)==1
s=s.replace(needle,'            item(key = "cold_diagnostic") { TextButton(onClick = onDiagnostic) { Text("Первый запрос через VPN") } }\n'+needle);p.write_text(s)
