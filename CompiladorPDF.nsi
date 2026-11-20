Unicode true
RequestExecutionLevel user

!include "MUI2.nsh"

Name "Compilador PDF"
OutFile "DistribucionApp\CompiladorPDF_Instalador.exe"
InstallDir "$LOCALAPPDATA\Programs\CompiladorPDF"
SetCompressor /SOLID lzma

!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_SHOWREADME "$INSTDIR\ayuda.pdf"
!define MUI_FINISHPAGE_SHOWREADME_TEXT "Ver ayuda"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_LANGUAGE "Spanish"

Section "Instalar Compilador PDF" SEC_INSTALL
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  File /oname=CompiladorPDF.exe "DistribucionApp\app_compilador_sin_consola.exe"
  File /oname=ayuda.pdf "DistribucionApp\ayuda.pdf"

  SetOutPath "$INSTDIR\gs"
  File /r "DistribucionApp\gs\*"

  CreateDirectory "$SMPROGRAMS\Compilador PDF"
  CreateShortCut "$SMPROGRAMS\Compilador PDF\Compilador PDF.lnk" "$INSTDIR\CompiladorPDF.exe" "" "$INSTDIR\CompiladorPDF.exe" 0 SW_SHOWNORMAL "" "$INSTDIR"
SectionEnd
