"""Expose the existing app/location rule editor directly from the main drawer."""
from pathlib import Path
import sys
from xml.sax.saxutils import escape
r=Path(sys.argv[1])/'V2rayNG/app/src/main'
src=r/'java/com/v2ray/ang/ui'
def replace(path,old,new):
    p=src/path;s=p.read_text();assert s.count(old)==1,(str(p),old);p.write_text(s.replace(old,new,1))
replace(Path('main/MainDrawer.kt'),
    '    Routing(R.drawable.ic_outline_filter_alt_24, R.string.title_ural_routing),',
    '    Routing(R.drawable.ic_outline_filter_alt_24, R.string.title_ural_routing),\n    AppLocations(R.drawable.ic_per_apps_24dp, R.string.app_locations_menu),')
replace(Path('main/MainDrawer.kt'),'    MainDestination.Routing,','    MainDestination.AppLocations,\n    MainDestination.Routing,')
replace(Path('main/MainActivity.kt'),
    '            MainDestination.Routing -> Intent(this, com.v2ray.ang.ui.routing.UralRoutingActivity::class.java)',
    '            MainDestination.AppLocations -> Intent(this, com.v2ray.ang.ui.routing.UralRulesActivity::class.java)\n            MainDestination.Routing -> Intent(this, com.v2ray.ang.ui.routing.UralRoutingActivity::class.java)')
replace(Path('routing/UralRulesActivity.kt'),
    '                    text = stringResource(R.string.rules_intro),',
    '                    text = stringResource(R.string.app_locations_help) + "\\n\\n" + stringResource(R.string.rules_intro),')
translations={
'':('Apps and locations','Choose a VPN location for selected apps, independently of the main connection. Tap +, add an application rule, select apps, then choose the primary location and up to two backups.'),
'ru':('Приложения и локации','Назначьте выбранным приложениям свою VPN-локацию независимо от основного подключения. Нажмите +, добавьте правило для приложений, отметьте нужные приложения и выберите основную локацию и до двух резервных.'),
'de':('Apps und Standorte','Weisen Sie ausgewählten Apps unabhängig von der Hauptverbindung einen VPN-Standort zu. Tippen Sie auf +, fügen Sie eine App-Regel hinzu, wählen Sie Apps und dann den Hauptstandort und bis zu zwei Ersatzstandorte aus.'),
'es':('Aplicaciones y ubicaciones','Asigne una ubicación VPN a las aplicaciones elegidas, independientemente de la conexión principal. Pulse +, añada una regla de aplicaciones, seleccione las aplicaciones y elija una ubicación principal y hasta dos de reserva.'),
'zh-rCN':('应用与节点','为所选应用单独指定 VPN 节点，不受主连接影响。点击 +，添加应用规则，选择应用，再选择主节点和最多两个备用节点。'),
'zh-rTW':('應用程式與節點','為所選應用程式單獨指定 VPN 節點，不受主連線影響。點選 +，新增應用程式規則，選取應用程式，再選擇主要節點與最多兩個備用節點。'),
'vi':('Ứng dụng và vị trí','Chọn vị trí VPN riêng cho các ứng dụng, độc lập với kết nối chính. Nhấn +, thêm quy tắc ứng dụng, chọn ứng dụng rồi chọn vị trí chính và tối đa hai vị trí dự phòng.'),
'fa':('برنامه‌ها و موقعیت‌ها','برای برنامه‌های انتخابی، مستقل از اتصال اصلی یک موقعیت VPN تعیین کنید. روی + بزنید، قانون برنامه اضافه کنید، برنامه‌ها را انتخاب کنید و سپس موقعیت اصلی و حداکثر دو موقعیت پشتیبان را برگزینید.'),
'ar':('التطبيقات والمواقع','عيّن موقع VPN للتطبيقات المختارة بشكل مستقل عن الاتصال الرئيسي. اضغط +، وأضف قاعدة للتطبيقات، وحدد التطبيقات ثم الموقع الرئيسي وما يصل إلى موقعين احتياطيين.'),
'az':('Tətbiqlər və məkanlar','Seçilmiş tətbiqlər üçün əsas bağlantıdan asılı olmayan VPN məkanı təyin edin. + düyməsinə toxunun, tətbiq qaydası əlavə edin, tətbiqləri, əsas məkanı və ən çox iki ehtiyat məkanı seçin.'),
'bn':('অ্যাপ ও অবস্থান','মূল সংযোগ থেকে আলাদাভাবে নির্বাচিত অ্যাপের জন্য VPN অবস্থান নির্ধারণ করুন। + চাপুন, অ্যাপের নিয়ম যোগ করুন, অ্যাপ নির্বাচন করুন এবং প্রধান অবস্থান ও সর্বোচ্চ দুটি বিকল্প অবস্থান বেছে নিন।'),
'bqi-rIR':('برنومه‌یا و جاها','وا برنومه‌یای انتخاب‌کرده، جدا ز اتصال اصلی، یه جای VPN انتخاب کنین. رو + بزنین، قانون برنومه اضافه کنین، برنومه‌یا و جای اصلی و تا دو جای جایگزین انتخاب کنین.'),
}
for locale,(title,help_text) in translations.items():
    d=r/'res'/('values'+('-'+locale if locale else ''));d.mkdir(parents=True,exist_ok=True)
    content='<?xml version="1.0" encoding="utf-8"?>\n<resources>\n'
    for key,value in [('app_locations_menu',title),('app_locations_help',help_text)]:
        content+=f'    <string name="{key}">{escape(value)}</string>\n'
    (d/'ural_app_locations.xml').write_text(content+'</resources>\n')
print('APP_LOCATIONS_DRAWER_AND_GUIDE_READY')
