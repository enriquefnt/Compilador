Unicode true
RequestExecutionLevel admin

!include "MUI2.nsh"

Name "Compilador PDF"
OutFile "DistribucionApp\CompiladorPDF_Instalador.exe"
InstallDir "$PROGRAMFILES64\CompiladorPDF"
SetCompressor /SOLID lzma

!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_SHOWREADME "$INSTDIR\ayuda.pdf"
!define MUI_FINISHPAGE_SHOWREADME_TEXT "Ver ayuda"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_LANGUAGE "Spanish"

Section "Instalar Compilador PDF" SEC_INSTALL
  SetShellVarContext current
  Delete "$DESKTOP\Carpeta Compilador PDF.lnk"
  Delete "$DESKTOP\Compilador PDF.lnk"
  Delete "$SMPROGRAMS\Compilador PDF\Compilador PDF.lnk"
  Delete "$SMPROGRAMS\Compilador PDF\Desinstalar Compilador PDF.lnk"
  RMDir "$SMPROGRAMS\Compilador PDF"

  SetShellVarContext all
  SetRegView 64
  SetOutPath "$INSTDIR"
  File /oname=CompiladorPDF.exe "DistribucionApp\app_compilador_sin_consola.exe"
  File /oname=ayuda.pdf "DistribucionApp\ayuda.pdf"
  File "DistribucionApp\compilador_pdf.ico"

  SetOutPath "$INSTDIR\gs"
  File /r "DistribucionApp\gs\*"

  CreateDirectory "$SMPROGRAMS\Compilador PDF"
  CreateShortCut "$SMPROGRAMS\Compilador PDF\Compilador PDF.lnk" "$INSTDIR\CompiladorPDF.exe" "" "$INSTDIR\compilador_pdf.ico" 0 SW_SHOWNORMAL "" "$INSTDIR"

  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\CompiladorPDF" "DisplayName" "Compilador PDF"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\CompiladorPDF" "InstallLocation" "$INSTDIR"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\CompiladorPDF" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\CompiladorPDF" "DisplayIcon" "$INSTDIR\compilador_pdf.ico"
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\CompiladorPDF" "NoModify" 1
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\CompiladorPDF" "NoRepair" 1

  CreateShortCut "$SMPROGRAMS\Compilador PDF\Desinstalar Compilador PDF.lnk" "$INSTDIR\Uninstall.exe"
SectionEnd

Section /o "Agregar icono al escritorio" SEC_DESKTOP
  SetShellVarContext all
  CreateShortCut "$DESKTOP\Compilador PDF.lnk" "$INSTDIR\CompiladorPDF.exe" "" "$INSTDIR\compilador_pdf.ico" 0 SW_SHOWNORMAL "" "$INSTDIR"
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  Delete "$DESKTOP\Compilador PDF.lnk"
  Delete "$DESKTOP\Carpeta Compilador PDF.lnk"
  Delete "$SMPROGRAMS\Compilador PDF\Compilador PDF.lnk"
  Delete "$SMPROGRAMS\Compilador PDF\Desinstalar Compilador PDF.lnk"
  RMDir "$SMPROGRAMS\Compilador PDF"

  SetShellVarContext all
  Delete "$DESKTOP\Compilador PDF.lnk"
  Delete "$DESKTOP\Carpeta Compilador PDF.lnk"
  Delete "$SMPROGRAMS\Compilador PDF\Compilador PDF.lnk"
  Delete "$SMPROGRAMS\Compilador PDF\Desinstalar Compilador PDF.lnk"
  RMDir "$SMPROGRAMS\Compilador PDF"

  SetRegView 64
  Delete "$INSTDIR\CompiladorPDF.exe"
  Delete "$INSTDIR\ayuda.pdf"
  Delete "$INSTDIR\compilador_pdf.ico"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir /r "$INSTDIR\gs"
  RMDir "$INSTDIR"

  DeleteRegKey HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\CompiladorPDF"
SectionEnd

Function .onInit
  SectionSetFlags ${SEC_DESKTOP} ${SF_SELECTED}
FunctionEnd
