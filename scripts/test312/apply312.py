import pathlib, sys
r = pathlib.Path(sys.argv[1])
here = pathlib.Path(__file__).parent
src = 'V2rayNG/app/src/main/java/com/v2ray/ang/'
def change(path, old, new):
    p = r / path
    s = p.read_text()
    if s.count(old) != 1:
        raise SystemExit('TEST312 source changed: ' + path + ' ' + old[:90])
    p.write_text(s.replace(old, new, 1))

(r/src/'ui/routing/UralRuleEditorPolicy.kt').write_text((here/'UralRuleEditorPolicy.kt').read_text())
test = r/'V2rayNG/app/src/test/java/com/v2ray/ang/ui/routing'
test.mkdir(parents=True, exist_ok=True)
(test/'UralRuleEditorPolicyTest.kt').write_text((here/'UralRuleEditorPolicyTest.kt').read_text())

# Editor-owned platform/config work runs in the existing feature ViewModel, not Compose.
vm = src + 'ui/routing/UralRulesViewModel.kt'
change(vm, 'import android.app.Application', '''import android.app.Application
import android.os.Build
import androidx.lifecycle.viewModelScope
import com.v2ray.ang.core.CoreConfigManager
import com.v2ray.ang.handler.SettingsManager
import com.v2ray.ang.handler.UralRuleLocations
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext''')
change(vm, '    init {', '''    private val _editor = MutableStateFlow(UralRuleEditorState())
    internal val editor: StateFlow<UralRuleEditorState> = _editor.asStateFlow()
    private var editorJob: Job? = null

    internal fun prepareEditor(routeOnlyChange: Boolean? = null) {
        if (routeOnlyChange != null && _editor.value.loading) return
        editorJob?.cancel()
        _editor.value = _editor.value.copy(loading = true, failed = false)
        editorJob = viewModelScope.launch {
            try {
                val next = withContext(Dispatchers.IO) {
                    if (routeOnlyChange != null) {
                        MmkvManager.encodeSettings(AppConfig.PREF_ROUTE_ONLY_ENABLED, routeOnlyChange)
                    }
                    val routeOnly = MmkvManager.decodeSettingsBool(AppConfig.PREF_ROUTE_ONLY_ENABLED, false)
                    val locations = MmkvManager.decodeAllServerList().mapNotNull { id ->
                        val profile = MmkvManager.decodeServerConfig(id) ?: return@mapNotNull null
                        try {
                            UralRuleLocations.importOutbounds(CoreConfigManager.ruleLocationConfig(app, id), "ural_rule_preview")
                            id to profile.remarks
                        } catch (e: CancellationException) {
                            throw e
                        } catch (e: Exception) {
                            LogUtil.w(AppConfig.TAG, "Rule editor: incompatible location $id (${e.javaClass.simpleName})")
                            null
                        }
                    }
                    UralRuleEditorState(
                        loading = false, locations = locations, routeOnly = routeOnly,
                        blocker = UralRuleEditorPolicy.blocker(Build.VERSION.SDK_INT,
                            SettingsManager.isVpnMode(), SettingsManager.isUsingHevTun(), routeOnly)
                    )
                }
                _editor.value = next
                if (routeOnlyChange != null) SettingsChangeManager.makeRestartService()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                LogUtil.e(AppConfig.TAG, "Rule editor: failed to load routing requirements", e)
                _editor.value = _editor.value.copy(loading = false, failed = true)
            }
        }
    }

    init {''')

ui = src + 'ui/routing/UralRulesActivity.kt'
change(ui, 'import android.content.Intent', '''import android.content.Intent
import android.app.Activity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.material3.Switch
import com.v2ray.ang.ui.apppicker.AppPickerActivity''')
change(ui, '    @Composable\n    override fun ScreenContent()', '''    override fun onResume() {
        super.onResume()
        viewModel.prepareEditor()
    }

    @Composable
    override fun ScreenContent()''')
change(ui, '        val rules by viewModel.rules.collectAsStateWithLifecycle()', '''        val rules by viewModel.rules.collectAsStateWithLifecycle()
        val editorState by viewModel.editor.collectAsStateWithLifecycle()''')
change(ui, '            rules = rules,', '''            rules = rules,
            editorState = editorState,
            onRouteOnlyChange = { viewModel.prepareEditor(it) },
            onReloadEditor = { viewModel.prepareEditor() },''')
change(ui, 'fun UralRulesScreen(\n    rules: List<RulesetItem>,', '''internal fun UralRulesScreen(
    rules: List<RulesetItem>,
    editorState: UralRuleEditorState,
    onRouteOnlyChange: (Boolean) -> Unit,
    onReloadEditor: () -> Unit,''')
change(ui, '    var editing by remember { mutableStateOf<RulesetItem?>(null) }', '''    var editingId by rememberSaveable { mutableStateOf<String?>(null) }
    val editing = rules.firstOrNull { it.id == editingId }''')
change(ui, '                                    editing = null', '                                    editingId = null')
change(ui, '                        editing = rule', '                        editingId = rule.id')
change(ui, '            rule = editing,', '''            rule = editing,
            editorState = editorState,
            onRouteOnlyChange = onRouteOnlyChange,
            onReloadEditor = onReloadEditor,''')
change(ui, 'private fun RuleEditorDialog(\n    rule: RulesetItem?,', '''private fun RuleEditorDialog(
    rule: RulesetItem?,
    editorState: UralRuleEditorState,
    onRouteOnlyChange: (Boolean) -> Unit,
    onReloadEditor: () -> Unit,''')
p = r/ui
s = p.read_text()
start = s.index('    val locations = remember {', s.index('private fun RuleEditorDialog('))
end = s.index('    val none = ', start)
s = s[:start] + '''    val locations = editorState.locations
    val pickerTitle = stringResource(R.string.rule312_choose_apps)
    val appPicker = rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        if (result.resultCode == Activity.RESULT_OK) {
            values = AppPickerActivity.getSelectedPackages(result.data).joinToString("\\n")
        }
    }
''' + s[end:]
p.write_text(s)
change(ui, '''    val valid = (actionIndex != 3 || options.any { it.first == first && first.isNotEmpty() }) &&
        (typeIndex != 2 || SettingsManager.canUseProcessRouting()) && values.split('\\n', ',', ' ').any { it.isNotBlank() }''', '''    val entries = UralRuleEditorPolicy.entries(values)
    val blocker = if (typeIndex == 2) editorState.blocker else null
    val valid = entries.isNotEmpty() && (typeIndex != 2 || (!editorState.loading && !editorState.failed && blocker == null)) &&
        (actionIndex != 3 || (!editorState.loading && !editorState.failed && options.any { it.first == first && first.isNotEmpty() }))''')
change(ui, 'Column(modifier = Modifier.verticalScroll(rememberScrollState())) {', '''Column(modifier = Modifier
                .windowInsetsPadding(WindowInsets.navigationBars)
                .imePadding()
                .verticalScroll(rememberScrollState())) {''')
change(ui, '''                FormTextField(
                    label = stringResource(R.string.rules_field_values),
                    value = values,
                    onValueChange = { values = it },
                    minLines = 3,
                    maxLines = 6
                )''', '''                if (typeIndex == 2) {
                    TextButton(onClick = {
                        appPicker.launch(AppPickerActivity.createIntent(context, entries, pickerTitle))
                    }) { Text(stringResource(R.string.rule312_choose_apps)) }
                    Text(stringResource(R.string.rule312_selected_count, entries.size),
                        style = MaterialTheme.typography.bodyMedium)
                    FormTextField(
                        label = stringResource(R.string.rule312_packages), value = values,
                        onValueChange = { values = it }, minLines = 2, maxLines = 4
                    )
                    Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text(stringResource(R.string.title_pref_route_only_enabled))
                            Text(stringResource(R.string.summary_pref_route_only_enabled), style = MaterialTheme.typography.bodySmall)
                        }
                        Switch(checked = editorState.routeOnly, onCheckedChange = onRouteOnlyChange,
                            enabled = !editorState.loading,
                            modifier = Modifier.semantics { contentDescription = pickerRouteOnlyLabel })
                    }
                    if (editorState.loading) Text(stringResource(R.string.rule312_loading))
                    if (editorState.failed) {
                        Text(stringResource(R.string.rule312_load_error), color = MaterialTheme.colorScheme.error)
                        TextButton(onClick = onReloadEditor) { Text(stringResource(R.string.rule312_retry)) }
                    }
                    blocker?.let {
                        val message = when (it) {
                            UralRuleEditorPolicy.Blocker.ANDROID_VERSION -> R.string.rule312_android_required
                            UralRuleEditorPolicy.Blocker.VPN_MODE -> R.string.rule312_vpn_required
                            UralRuleEditorPolicy.Blocker.HEV_TUN -> R.string.rule312_hev_disable
                            UralRuleEditorPolicy.Blocker.ROUTE_ONLY -> R.string.rule312_route_only_enable
                        }
                        Text(stringResource(message), color = MaterialTheme.colorScheme.error)
                    }
                } else {
                    FormTextField(
                        label = stringResource(R.string.rules_field_values), value = values,
                        onValueChange = { values = it }, minLines = 3, maxLines = 6
                    )
                }''')
change(ui, 'import androidx.compose.ui.Modifier', '''import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.contentDescription''')
change(ui, '    val pickerTitle = stringResource(R.string.rule312_choose_apps)', '''    val pickerTitle = stringResource(R.string.rule312_choose_apps)
    val pickerRouteOnlyLabel = stringResource(R.string.title_pref_route_only_enabled)''')
change(ui, '                if (typeIndex == 2) Text(stringResource(R.string.rule311_apps_hint), style = MaterialTheme.typography.bodySmall)', '''                if (actionIndex == 3 && !editorState.loading && !editorState.failed && first.isEmpty()) {
                    Text(stringResource(R.string.rule312_primary_required), color = MaterialTheme.colorScheme.error)
                }''')
change(ui, '''                    val entries = values.split('\\n', ',', ' ')
                        .map { it.trim() }
                        .filter { it.isNotEmpty() }''', '                    val entries = UralRuleEditorPolicy.entries(values)')
# Existing unused imports came from test311's synchronous preview and gate.
p=r/ui
s=p.read_text().replace('import com.v2ray.ang.handler.MmkvManager\n', '').replace('import com.v2ray.ang.handler.SettingsManager\n', '')
p.write_text(s)

labels = {
 'rule312_choose_apps': ('Choose applications', 'Выбрать приложения'),
 'rule312_selected_count': ('Selected: %1$d', 'Выбрано: %1$d'),
 'rule312_packages': ('Selected packages (editable)', 'Выбранные пакеты (можно изменить)'),
 'rule312_loading': ('Checking routing requirements…', 'Проверка условий маршрутизации…'),
 'rule312_load_error': ('Could not load routing settings. Try again.', 'Не удалось прочитать настройки маршрутизации. Повторите попытку.'),
 'rule312_retry': ('Retry', 'Повторить'),
 'rule312_android_required': ('Application rules require Android 10 or later.', 'Правила приложений требуют Android 10 или новее.'),
 'rule312_vpn_required': ('Select VPN mode to use application rules.', 'Для правил приложений выберите режим VPN.'),
 'rule312_hev_disable': ('Turn off Hev TUN in settings to use application rules.', 'Для правил приложений выключите Hev TUN в настройках.'),
 'rule312_route_only_enable': ('Enable routeOnly above to save an application rule. This setting applies to all profiles; reconnect VPN after saving.', 'Включите routeOnly выше, чтобы сохранить правило приложения. Это общая настройка для профилей; после сохранения переподключите VPN.'),
 'rule312_primary_required': ('Choose the primary location.', 'Выберите основную локацию.'),
}
from xml.sax.saxutils import escape
for locale in ['values','values-ru','values-zh-rCN','values-zh-rTW','values-vi','values-fa','values-ar','values-az','values-bn','values-bqi-rIR']:
    dest=r/'V2rayNG/app/src/main/res'/locale/'ural312.xml'
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text('<resources>\n'+''.join(f'    <string name="{key}">{escape(v[1 if locale=="values-ru" else 0])}</string>\n' for key,v in labels.items())+'</resources>\n')
print('TEST312_APP_PICKER_AND_ROUTEONLY_APPLIED')
