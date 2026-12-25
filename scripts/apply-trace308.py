import pathlib,sys
r=pathlib.Path(sys.argv[1])
def change(path,old,new,count=1):
 p=r/path;s=p.read_text()
 if s.count(old)!=count:raise SystemExit("Source changed: "+path)
 p.write_text(s.replace(old,new))
change('V2rayNG/app/src/main/java/com/v2ray/ang/core/CoreConfigManager.kt',
 '        UralEndpointHosts.apply(json)',
 '        UralEndpointHosts.apply(json)\n        com.v2ray.ang.handler.UralCoreTrace.apply(json, configContext.context)',2)
change('V2rayNG/app/src/main/java/com/v2ray/ang/ui/main/UralColdCheckActivity.kt',
 '            Text(report)',
 '''            Text("Журнал ядра содержит домены и IP. Включи запись, дождись перезапуска, один раз открой медленный сайт в браузере, скопируй журнал, затем выключи запись.")
            TextButton(enabled=!busy,onClick={
                val enabled=!com.v2ray.ang.handler.UralCoreTrace.enabled()
                com.v2ray.ang.handler.UralCoreTrace.setEnabled(applicationContext,enabled)
                com.v2ray.ang.helper.MessageHelper.sendMsg2Service(applicationContext,com.v2ray.ang.AppConfig.MSG_STATE_RESTART, "")
                report=if(enabled) "Запись включена. Ядро перезапускается. Открой сайт в браузере." else "Запись выключена. Ядро перезапускается."
            }) { Text("Включить / выключить журнал ядра") }
            TextButton(enabled=!busy,onClick={
                report=runCatching { com.v2ray.ang.handler.UralCoreTrace.report(applicationContext) }.getOrElse { "Не удалось прочитать журнал" }
                (getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager)
                    .setPrimaryClip(ClipData.newPlainText("UralVPN core trace",report))
            }) { Text("Скопировать журнал ядра") }
            Text(report)''')
