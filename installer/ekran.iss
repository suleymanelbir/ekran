; ekran kurucusu (Inno Setup 6). build.ps1 derler:
;   ISCC /DAppVersion=0.1.0 /DSourceDir=dist\ekran /DOutputDir=dist /DIconFile=build\ekran.ico ekran.iss
; Yönetici izni istemez; kullanıcının klasörüne (%LOCALAPPDATA%\Programs\ekran) kurulur.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\dist\ekran"
#endif
#ifndef OutputDir
  #define OutputDir "..\dist"
#endif
#ifndef IconFile
  #define IconFile "..\build\ekran.ico"
#endif

#define AppName "ekran"
#define AppExe "ekran.exe"
; Son sayfadaki metin/bağlantı ve GitHub adresi src/ekran/data/projects.json'dan gelir
; (make_assets.py build\installer_links.iss dosyasına yazar).
#ifndef LinksFile
  #define LinksFile "..\build\installer_links.iss"
#endif
#include LinksFile
; Eski build\installer_links.iss dosyalarında İngilizce metin yoksa Türkçesi kullanılır
#ifndef FinishTextEn
  #define FinishTextEn FinishText
#endif
#ifndef FinishLinkTextEn
  #define FinishLinkTextEn FinishLinkText
#endif
; VersionInfoVersion yalnız rakam kabul eder: "0.1.0.dev0" -> "0.1.0"
#define NumVersion Copy(AppVersion, 1, (Pos(".dev", AppVersion) > 0 ? Pos(".dev", AppVersion) - 1 : Len(AppVersion)))

[Setup]
AppId={{6F0B3C2E-8D41-4E7A-9B1C-3A5E2D7F9C10}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Süleyman Elbir
AppPublisherURL={#GithubURL}
AppSupportURL={#GithubURL}
AppUpdatesURL={#GithubURL}
VersionInfoVersion={#NumVersion}
VersionInfoDescription={#AppName} kurulumu
; Kullanıcı kurulumu: yönetici izni yok, {autopf} = %LOCALAPPDATA%\Programs
PrivilegesRequired=lowest
DefaultDirName={autopf}\{#AppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
DisableReadyPage=yes
UsePreviousAppDir=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#OutputDir}
OutputBaseFilename={#AppName}-{#AppVersion}-setup
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
; Derleyici 32 bit: büyük sözlük ayrı süreçte daha az bellek sorunu çıkarır
SolidCompression=yes
LZMAUseSeparateProcess=yes
WizardStyle=modern
; Dil sorulmaz: Windows arayüz dili Türkçe ise Türkçe, değilse İngilizce (ilk dil)
ShowLanguageDialog=no
LanguageDetectionMethod=uilanguage
; Güncellemede/kaldırmada çalışan ekran.exe'yi kapat
CloseApplications=force
RestartApplications=no

[Languages]
; Sihirbaz Windows'un diline göre açılır: Türkçe değilse İngilizce
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"

[CustomMessages]
turkish.AutoStart=Windows açılınca ekran'ı başlat
turkish.OtherTasks=Diğer seçenekler:
turkish.LaunchApp=ekran'ı şimdi başlat
turkish.FinishText={#FinishText}
turkish.FinishLinkText={#FinishLinkText}
turkish.ShortcutComment=Ekran kaydedici
english.AutoStart=Start ekran when Windows starts
english.OtherTasks=Other options:
english.LaunchApp=Start ekran now
english.FinishText={#FinishTextEn}
english.FinishLinkText={#FinishLinkTextEn}
english.ShortcutComment=Screen recorder

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "autostart"; Description: "{cm:AutoStart}"; GroupDescription: "{cm:OtherTasks}"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; Eski sürümden kalan dosyalar yeni sürüme karışmasın (kullanıcı verisi %APPDATA%\ekran'da, dokunulmaz)
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; Comment: "{cm:ShortcutComment}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#AppName}"; ValueData: """{app}\{#AppExe}"""; Tasks: autostart; Flags: uninsdeletevalue

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchApp}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM {#AppExe}"; Flags: runhidden; RunOnceId: "KillEkran"

[Code]
var
  FinishText: TNewStaticText;
  FinishLink: TNewStaticText;

{ Bağlantı yalnız tıklanınca tarayıcıda açılır; onay kutusu ya da otomatik açılma yok. }
procedure FinishLinkClick(Sender: TObject);
var
  Code: Integer;
begin
  ShellExecAsOriginalUser('open', '{#FinishURL}', '', '', SW_SHOWNORMAL, ewNoWait, Code);
end;

procedure InitializeWizard;
begin
  FinishText := TNewStaticText.Create(WizardForm);
  FinishText.Parent := WizardForm.FinishedPage;
  FinishText.Caption := CustomMessage('FinishText');
  FinishText.AutoSize := False;
  FinishText.WordWrap := True;

  FinishLink := TNewStaticText.Create(WizardForm);
  FinishLink.Parent := WizardForm.FinishedPage;
  FinishLink.Caption := CustomMessage('FinishLinkText');
  FinishLink.Hint := '{#FinishURL}';
  FinishLink.ShowHint := True;
  FinishLink.Cursor := crHand;
  FinishLink.Font.Style := [fsUnderline];
  FinishLink.Font.Color := clHotLight;
  FinishLink.OnClick := @FinishLinkClick;
end;

procedure CurPageChanged(CurPageID: Integer);
var
  Top: Integer;
begin
  if CurPageID = wpFinished then
  begin
    { "şimdi başlat" kutusunun altına yerleştir. RunList sayfanın sonuna kadar uzanır;
      önce satır sayısı kadar kısalt, yoksa metin görünür alanın dışında kalır. }
    if WizardForm.RunList.Visible then
    begin
      WizardForm.RunList.Height := ScaleY(24) * WizardForm.RunList.Items.Count;
      Top := WizardForm.RunList.Top + WizardForm.RunList.Height + ScaleY(20);
    end
    else
      Top := WizardForm.FinishedLabel.Top + WizardForm.FinishedLabel.Height + ScaleY(20);
    FinishText.Left := WizardForm.FinishedLabel.Left;
    FinishText.Width := WizardForm.FinishedLabel.Width;
    FinishText.Top := Top;
    FinishText.Height := ScaleY(34);
    FinishText.AdjustHeight;
    FinishLink.Left := WizardForm.FinishedLabel.Left;
    FinishLink.Top := FinishText.Top + FinishText.Height + ScaleY(4);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  { Yeniden kurulumda "Windows açılınca başlat" seçilmezse eski kaydı kaldır }
  if (CurStep = ssPostInstall) and not WizardIsTaskSelected('autostart') then
    RegDeleteValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', '{#AppName}');
end;
