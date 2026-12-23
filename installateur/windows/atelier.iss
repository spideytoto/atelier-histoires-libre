; Installateur Windows de l'Atelier d'histoires : pour la personne connectée, sans droits d'administrateur.
#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
AppId={{8C0B1E0A-6C3F-4C0E-9D5B-6A1D3F2E7B51}
AppName=Atelier d'histoires
AppVersion={#Version}
AppPublisherURL=https://github.com/spideytoto/atelier-histoires-libre
DefaultDirName={autopf}\AtelierHistoires
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
DisableDirPage=yes
LicenseFile=paquet\LICENSE
OutputDir=sortie
OutputBaseFilename=Atelier-histoires-installation
SetupIconFile=atelier.ico
UninstallDisplayIcon={app}\atelier.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[InstallDelete]
; une mise à jour ne doit pas laisser d'anciens fichiers
Type: filesandordirs; Name: "{app}\appli"
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\conteur"
Type: filesandordirs; Name: "{app}\images"
Type: filesandordirs; Name: "{app}\base"

[Files]
Source: "paquet\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Tasks]
Name: bureau; Description: "Mettre une icône sur le Bureau"

[Icons]
Name: "{autoprograms}\Atelier d'histoires"; Filename: "{app}\python\python.exe"; Parameters: """{app}\atelier.py"" --fenetre --donnees ""{code:Donnees}"""; WorkingDir: "{app}"; IconFilename: "{app}\atelier.ico"
Name: "{autodesktop}\Atelier d'histoires"; Filename: "{app}\python\python.exe"; Parameters: """{app}\atelier.py"" --fenetre --donnees ""{code:Donnees}"""; WorkingDir: "{app}"; IconFilename: "{app}\atelier.ico"; Tasks: bureau

[Run]
Filename: "{app}\python\python.exe"; Parameters: """{app}\atelier.py"" --fenetre --donnees ""{code:Donnees}"""; WorkingDir: "{app}"; Description: "Ouvrir l'Atelier d'histoires"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Code]
var
  PageDonnees: TInputDirWizardPage;

procedure InitializeWizard;
begin
  PageDonnees := CreateInputDirPage(wpLicense, 'Tes histoires et les modèles', 'Où les ranger ?',
    'Les modèles sont lourds : prévois 20 à 40 Go libres. Choisis un autre disque si celui-ci est presque plein.', False, 'AtelierHistoires');
  PageDonnees.Add('');
  PageDonnees.Values[0] := GetPreviousData('Donnees', ExpandConstant('{param:DONNEES|{localappdata}\AtelierHistoires}'));
end;

function Donnees(Param: String): String;
begin
  Result := RemoveBackslashUnlessRoot(PageDonnees.Values[0]);
end;

procedure RegisterPreviousData(PreviousDataKey: Integer);
begin
  SetPreviousData(PreviousDataKey, 'Donnees', Donnees(''));
end;

procedure CurUninstallStepChanged(Etape: TUninstallStep);
var
  Dossier: String;
begin
  if (Etape <> usPostUninstall) or UninstallSilent then exit;
  Dossier := GetPreviousData('Donnees', '');
  { seulement un dossier qui est bien celui de l'Atelier }
  if (Dossier = '') or not FileExists(Dossier + '\reglages.json') then exit;
  if MsgBox('Effacer aussi tes histoires et les modèles téléchargés ?' + #13#10#13#10 + Dossier + #13#10#13#10 + 'C''est définitif.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
  begin
    DelTree(Dossier + '\base', True, True, True);
    DelTree(Dossier + '\images', True, True, True);
    DelTree(Dossier + '\journaux', True, True, True);
    DelTree(Dossier + '\modeles', True, True, True);
    DelTree(Dossier + '\moteurs', True, True, True);
    DelTree(Dossier + '\voix', True, True, True);
    DeleteFile(Dossier + '\moteurs.json');
    DeleteFile(Dossier + '\reglages.json');
    RemoveDir(Dossier);
  end;
end;
