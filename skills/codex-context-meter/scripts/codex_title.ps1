param([Parameter(Mandatory=$true)][long]$WindowHandle)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$root = [Windows.Automation.AutomationElement]::FromHandle([IntPtr]$WindowHandle)
$documentId = [Windows.Automation.PropertyCondition]::new(
    [Windows.Automation.AutomationElement]::AutomationIdProperty, 'RootWebArea')
while ($true) {
    try {
        $document = $root.FindFirst([Windows.Automation.TreeScope]::Descendants, $documentId)
        $title = if ($document) { $document.Current.Name } else { '' }
        [Console]::WriteLine((ConvertTo-Json -InputObject ([string]$title) -Compress))
    } catch {
        [Console]::WriteLine('""')
    }
    Start-Sleep -Milliseconds 750
}
