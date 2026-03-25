import os
import sys
import wx
from Core import SettingsManager, AppVersion, FarmSimHelper
from Gui import MainFrame

_ = wx.GetTranslation

class ADEditorApp(wx.App):

    def __init__(self, forcedLng=wx.LANGUAGE_DEFAULT):
        self._forcedLang = forcedLng
        self._locale = None
        wx.App.__init__(self)

    def OnInit(self):
        print("Running wxPython " + wx.version())
        v = AppVersion()
        self.SetAppName(v.getAppName(short=True))

        # Initialize the SettingsManager and read the settings file if any
        optMngr = SettingsManager()
        optMngr.ReadSettings()

        # Define the interface language if needed
        bI18N = optMngr.ProhibitI18N is False
        sLngSHort = 'en'
        if wx.GetKeyState(wx.WXK_SHIFT) is True:
            bI18N = not bI18N

        if bI18N is True:
            self.InitLanguage()
            sLngSHort = self._locale.GetCanonicalName()[0:2]

        self._initializeFsPathsAtStartup()

        frm = MainFrame()
        sHelpFile = self._findHelpFile(sLngSHort)
        frm._hlpController = self._createHelpController(sHelpFile)

        self.hlpProvider = wx.HelpControllerHelpProvider()
        wx.HelpProvider.Set(self.hlpProvider)
        self.hlpProvider.SetHelpController(frm._hlpController)

        print(f"Using help file: {sHelpFile}")

        if not frm._hlpController.Initialize(sHelpFile):
            print(f"Warning: Unable to initialize help with {sHelpFile}")

        self.SetTopWindow(frm)
        frm.Show()
        wx.CallAfter(self._showStartupFsInfoIfNeeded, frm)

        return True

    def OnExit(self):
        # Write the settings file if the options/config has been modified
        optMngr = SettingsManager()
        if optMngr.Modified:
            optMngr.SaveSettings()

        print("Exiting from a wxPython application")
        return wx.App.OnExit(self)

    def InitLanguage(self):
        wx.Locale.AddCatalogLookupPathPrefix("./langs")
        self._locale = wx.Locale()
        if self._locale.Init(self._forcedLang, ):
            print("Language initialized to " + self._locale.GetCanonicalName())
            self._locale.AddCatalog("adeditor")
        else:
            print("Unable to initialize language to " + self._locale.GetCanonicalName())

    def _initializeFsPathsAtStartup(self):
        settings = SettingsManager()
        self._fsInstallDetectedAtStartup = False
        self._fsInstallStillMissingAtStartup = False

        helper = FarmSimHelper(25)
        if helper.refreshPathsFromSettings(auto_detect_install=False):
            return

        if helper.refreshPathsFromSettings(auto_detect_install=True):
            self._fsInstallDetectedAtStartup = True
        else:
            if settings.FsInstallPath:
                settings.FsInstallPath = ""
            self._fsInstallStillMissingAtStartup = True

    def _showStartupFsInfoIfNeeded(self, parent):
        ico, msg = None, None
        if self._fsInstallDetectedAtStartup:
            ico = wx.ICON_INFORMATION
            msg = _("The Farming Simulator 25 installation folder was found automatically.\n"
                    "You can change this value later in Preferences, on the Advanced tab.")
        elif self._fsInstallStillMissingAtStartup:
            msg = _("The Farming Simulator 25 installation folder could not be found automatically.\n"
                    "Please set it manually in Preferences, on the Advanced tab.")
            ico = wx.ICON_WARNING
        if msg and ico:
            wx.MessageBox(msg,  _("FS25 Install Folder"), wx.OK | ico, parent)

    def _findHelpFile(self, lang_short):
        candidates = []

        if sys.platform.startswith("win"):
            candidates.append(os.path.join("./langs", f"Help-ADEditor-{lang_short}.chm"))
            if lang_short != "en":
                candidates.append(os.path.join("./langs", "Help-ADEditor-en.chm"))

        candidates.append(os.path.join("./langs", f"Help-ADEditor-{lang_short}.zip"))
        if lang_short != "en":
            candidates.append(os.path.join("./langs", "Help-ADEditor-en.zip"))

        for candidate in candidates:
            if os.path.isfile(candidate):
                return candidate

        return candidates[-1]

    def _createHelpController(self, help_file):
        if help_file.lower().endswith(".chm") and sys.platform.startswith("win") and hasattr(wx, "HelpController"):
            return wx.HelpController()

        wx.FileSystem.AddHandler(wx.ArchiveFSHandler())
        return wx.html.HtmlHelpController()
