from logging import log
import os
import re
from xml.etree.ElementTree import ElementTree, Element, SubElement
import xml.etree.ElementTree as ETree
import wx

_ = wx.GetTranslation

class FarmSimHelper(object):
    """
    Singleton class to help with Farming Simulator related tasks
    Only one instance of this class is created, and every one can access it
    """
    _instance = None
    # Farming Simulator related settings
    _known_fs_versions = [22, 25]
    _fs_version = 25
    _fs_base_path = ""
    _fs_data_path = ""
    _fs_user_path = ""
    _fs_mods_path = ""

    def __new__(cls, version=25):
        if cls._instance is None:
            cls._instance = super(FarmSimHelper, cls).__new__(cls)
            cls._instance.Initialize(version)
            if version not in cls._known_fs_versions:
                print("⚠️ Warning: Unknown Farming Simulator version %d" % version)
            else:
                print("FarmSimHelper initialized with version %d" % version)
        return cls._instance

    def Initialize(self, version):
        """
        Singleton instance initialization
        """
        # Farming Simulator version
        self._fs_version = version
        # Default install directory based on version
        self._fs_base_path = self._findFsInstallPath()
        # Default data path
        self._fs_data_path = os.path.join(self._fs_base_path, "data")
        # Default user path
        self._fs_user_path = os.path.join(wx.StandardPaths.Get().GetDocumentsDir(), "My Games", f"FarmingSimulator20{self._fs_version}")
        # Check for custom mod path in gameSettings.xml
        gameSettingsxml_path = os.path.join(self._fs_user_path, "gameSettings.xml")

        if not os.path.exists(gameSettingsxml_path):
            print("Error: gameSettings.xml not found")
            self._fs_mods_path = os.path.join(self._fs_user_path, "mods")
            return

        try:
            gameSettingstree = ETree.parse(gameSettingsxml_path)
            gameSettingsroot = gameSettingstree.getroot()

            # Extract if mod folder override is active and extract the directory if so
            mod_folder_override = gameSettingsroot.find(".//modsDirectoryOverride").get(
                "active"
            )
            mod_folder_location = gameSettingsroot.find(".//modsDirectoryOverride").get(
                "directory"
            )
            if mod_folder_override == "false":
                print("Info: Mod Folder Override is False")
                self._fs_mods_path = os.path.join(self._fs_user_path, "mods")
                return

            self._fs_mods_path = mod_folder_location

        except Exception as e:
            print(f"Error parsing XML: {e}")
            self._fs_mods_path = os.path.join(self._fs_user_path, "mods")
            return
        
    def _parse_vdf_paths(self, vdf_path):
        """
        Parse Steam's libraryfolders.vdf file and extract all library paths.
        VDF format is Valve Data Format (proprietary).
        """
        paths = []
        try:
            with open(vdf_path, 'r', encoding='utf-8') as f:
                content = f.read()
                # Use regex to find all "path" values in the VDF file
                matches = re.findall(r'"path"\s*"([^"]+)"', content)
                for match in matches:
                    # Normalize path separators
                    path = match.replace("\\\\", os.sep).replace("/", os.sep)
                    if os.path.isdir(path):
                        paths.append(path)
                        # print(f"✓ Found Steam library: {path}")
        except Exception as e:
            print(f"⚠️  Error parsing libraryfolders.vdf: {e}")
        return paths
    
    def _findFsInSteamLibraries(self):
        version = self._fs_version
        dir_names = [f"Farming Simulator {version}", f"FarmingSimulator{version}"]

        try:
            import winreg
            try:
                # Get Steam installation path from registry
                steam_path = None
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 
                                   r"Software\Valve\Steam") as key:
                    steam_path, _ = winreg.QueryValueEx(key, "SteamPath")
                
                if steam_path:
                    # Normalize path
                    steam_path = steam_path.replace("/", os.sep)
                    
                    # Check main steamapps directory
                    for dir_name in dir_names:
                        fs_path = os.path.join(steam_path, "steamapps", "common", dir_name)
                        if self._isValidFsInstall(fs_path):
                            print(f"✓ Found FS{version} in Steam registry: {fs_path}")
                            return fs_path
                    
                    # Parse libraryfolders.vdf to get all Steam libraries
                    lib_folders_path = os.path.join(steam_path, "steamapps", "libraryfolders.vdf")
                    if os.path.exists(lib_folders_path):
                        lib_paths = self._parse_vdf_paths(lib_folders_path)
                        for lib_path in lib_paths:
                            for dir_name in dir_names:
                                fs_path = os.path.join(lib_path, "steamapps", "common", dir_name)
                                if self._isValidFsInstall(fs_path):
                                    print(f"✓ Found FS{version} in Steam library: {fs_path}")
                                    return fs_path
            except Exception as e:
                print(f"⚠️  Could not read Steam registry: {e}")
        except ImportError:
            print("⚠️  winreg module not available (not on Windows?)")
    
    def _findFsInUninstallRegKeys(self):
        """
        Search Windows uninstall registry keys for Farming Simulator install locations.
        """
        candidates = []
        try:
            import winreg
            uninstall_roots = [
                (
                    winreg.HKEY_LOCAL_MACHINE,
                    r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
                ),
                (
                    winreg.HKEY_LOCAL_MACHINE,
                    r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall",
                ),
                (
                    winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Uninstall",
                ),
            ]
            target_names = [
                f"Farming Simulator {self._fs_version}",
                f"FarmingSimulator{self._fs_version}",
                f"Farming Simulator 20{self._fs_version}",
                f"FarmingSimulator20{self._fs_version}",
            ]

            for hive, uninstall_root in uninstall_roots:
                try:
                    with winreg.OpenKey(hive, uninstall_root) as root_key:
                        subkey_count = winreg.QueryInfoKey(root_key)[0]

                        for i in range(subkey_count):
                            try:
                                subkey_name = winreg.EnumKey(root_key, i)
                                with winreg.OpenKey(root_key, subkey_name) as subkey:
                                    display_name = None
                                    install_location = None
                                    uninstall_string = None

                                    try:
                                        display_name, _ = winreg.QueryValueEx(
                                            subkey, "DisplayName"
                                        )
                                    except OSError:
                                        pass

                                    try:
                                        install_location, _ = winreg.QueryValueEx(
                                            subkey, "InstallLocation"
                                        )
                                    except OSError:
                                        pass

                                    try:
                                        uninstall_string, _ = winreg.QueryValueEx(
                                            subkey, "UninstallString"
                                        )
                                    except OSError:
                                        pass

                                    if display_name and any(
                                        name.lower() in display_name.lower()
                                        for name in target_names
                                    ):
                                        if install_location and os.path.isdir(
                                            install_location
                                        ):
                                            candidates.append(
                                                os.path.normpath(install_location)
                                            )
                                            continue

                                        # Sometimes only uninstall path exists; derive folder from it
                                        if uninstall_string:
                                            cleaned = uninstall_string.strip().strip('"')
                                            folder = os.path.dirname(cleaned)
                                            if os.path.isdir(folder):
                                                candidates.append(os.path.normpath(folder))
                            except OSError:
                                continue
                except OSError:
                    continue
        except ImportError:
            print("⚠️  winreg module not available (not on Windows?)")

        for path in candidates:
            if self._isValidFsInstall(path):
                print(f"✓ Found FS{self._fs_version} in uninstall registry: {path}")
                return path
    
    def _findFsInCommonLocations(self):
        version = self._fs_version
        dir_names = [
            f"Farming Simulator {version}",
            f"FarmingSimulator{version}",
            f"Farming Simulator 20{version}",
            f"FarmingSimulator20{version}",
            f"FS{version}"
        ]

        locations = []
        loc = os.environ.get("ProgramFiles", "C:\\Program Files")
        if os.path.isdir(loc):
            locations.append(loc)
        
        if "ProgramFiles(x86)" in os.environ:
            loc = os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)")
            if os.path.isdir(loc):
                locations.append(loc)
        
        for i in range(5):
            locations.append(chr(ord('C')+i) + ":")
            locations.append(chr(ord('C')+i) + ":\\Games")

        common_paths = []
        for loc in locations:
            for dir_name in dir_names:
                common_paths.append(os.path.join(loc, dir_name))

        for path in common_paths:
            if self._isValidFsInstall(path):
                print(f"✓ Found FS{version} in common location: {path}")
                return path
    
    def _isValidFsInstall(self, path):
        """
        Check whether a path looks like a valid Farming Simulator install.
        """
        if not path or not os.path.isdir(path):
            return False

        possible_exes = [
            f"FarmingSimulator20{self._fs_version}.exe",
            f"FarmingSimulator{self._fs_version}.exe",
        ]

        has_exe = any(os.path.isfile(os.path.join(path, exe)) for exe in possible_exes)
        has_data = os.path.isdir(os.path.join(path, "data"))
        has_maps = os.path.isdir(os.path.join(path, "data", "maps"))

        return has_exe and has_data and has_maps

    def _findFsInstallPath(self):
        """
        Try to find the Farming Simulator installation path based on the version.
        """
        version = self._fs_version
        dir_name = f"Farming Simulator {version}"

        # 1. Try Steam registry and libraryfolders.vdf
        fs_path = self._findFsInSteamLibraries()
        if fs_path:
            return fs_path
        
        # 2. Try windows registry uninstall keys
        fs_path = self._findFsInUninstallRegKeys()
        if fs_path:
            return fs_path
        
        # 3. Try common standalone install folders
        fs_path = self._findFsInCommonLocations()
        if fs_path:
            return fs_path
        
        # 3. Try environment variable if set
        env_var = f"FS{version}_PATH"
        if env_var in os.environ:
            fs_path = os.environ[env_var]
            if self._isValidFsInstall(fs_path):
                print(f"✓ Found FS{version} from environment variable {env_var}: {fs_path}")
                return fs_path
        
        # Fallback to default path
        print(f"⚠️  Could not find FS{version} installation automatically")
        return f"C:\\Program Files (x86)\\Steam\\steamapps\\common\\Farming Simulator {version}"
    
    def getFsVersion(self):
        """
        Return the Farming Simulator version actually used
        """
        return self._fs_version
    
    def getFsBasePath(self):
        """
        Return the Farming Simulator base installation path
        """
        return self._fs_base_path
    
    def getFsDataPath(self):
        """ 
        Return the Farming Simulator data path
        """
        return self._fs_data_path

    def getFsUserPath(self):
        """ 
        Return the Farming Simulator user path
        """
        return self._fs_user_path
    
    def isFS_Savegame(self, path):
        """
        Check if the given path is a valid Farming Simulator savegame folder
        """
        # A valid savegame folder should contain 'careerSavegame.xml' file
        savegame_file = os.path.join(path, "careerSavegame.xml")
        return os.path.isfile(savegame_file)

    def getMapFromSavegame(self, savegame_path, result_callback=None):
        """
        Extract map information from a savegame folder.
        
        Args:
            savegame_path: Path to the savegame folder
            result_callback: Optional callable to report progress/logs
            
        Returns:
            Dictionary with map info or None on failure
        """
        def log(msg):
            if result_callback:
                result_callback(msg)
            else:
                print(msg)

        log(_("Reading savegame data from:") + f" {savegame_path}")
        
        # 1. Parse careerSavegame.xml
        xml_path = os.path.join(savegame_path, "careerSavegame.xml")
        if not os.path.exists(xml_path):
            log(_("Error: careerSavegame.xml not found"))
            return None
            
        try:
            tree = ETree.parse(xml_path)
            root = tree.getroot()
            
            # Extract mapId (e.g., "FS25_New_American.SampleModMap" or "MapEU")
            map_id_node = root.find(".//settings/mapId")
            if map_id_node is None:
                log(_("Error: <mapId> tag not found in XML"))
                return None
                
            map_id = (map_id_node.text or "").strip()
            if not map_id:
                log(_("Error: <mapId> is empty in XML"))
                return None

            map_title = root.find(".//settings/mapTitle").text if root.find(".//settings/mapTitle") is not None else "Unknown Map"
            
            log(_("Found Map ID:") + f" {map_id}")
            log(_("Map Title:") + f" {map_title}")
            
        except Exception as e:
            log(f"Error parsing XML: {e}")
            return None

        # 2. Locate the map
        map_path, is_zip = self._findMapPath(map_id)
        
        if not map_path:
            log(_("Error: Map not found in game data or mods folder:") + f" {map_id}")
            return None
            
        log(_("Map found at:") + f" {map_path} ({'ZIP' if is_zip else 'Folder'})")
        
        # 3. Extract images
        log(_("Extracting map images (this may take a while)..."))
        images = self._extractMapImages(map_path, is_zip, log)
        
        return {
            "mapId": map_id,
            "mapTitle": map_title,
            "path": map_path,
            "isZip": is_zip,
            "images": images
        }

    def _findMapPath(self, map_id):
        """
        Find the map path (folder or zip) based on mapId
        
        Returns:
            Tuple (path, is_zip) or (None, False)
        """
        install_path = self.getFsBasePath()
        # Case 1: Base game map (e.g., "MapEU")
        # Check in game install directory / data / maps
        if "." not in map_id and install_path:
            base_maps_root = os.path.join(install_path, "data", "maps")

            candidates = [
                os.path.join(base_maps_root, map_id),
                (
                    os.path.join(base_maps_root, map_id[0].lower() + map_id[1:])
                    if map_id
                    else None
                ),
            ]
            for candidate in candidates:
                if candidate and os.path.isdir(candidate):
                    return candidate, False
        
        # Case 2: Mod map (e.g., "FS25_Name.MapClass") -> FS25_Name.zip
        # The zip name is usually the first part before the dot
        mod_zip_name = map_id.split('.')[0]
        
        # Check for ZIP file
        zip_candidate = os.path.join(self._fs_mods_path, f"{mod_zip_name}.zip")
        if os.path.isfile(zip_candidate):
            return zip_candidate, True
            
        # Check for unpacked mod folder
        folder_candidate = os.path.join(self._fs_mods_path, mod_zip_name)
        if os.path.isdir(folder_candidate):
            return folder_candidate, False
            
        return None, False

    def _extractMapImages(self, map_path, is_zip, log_func=None):
        """
        Extract overview and heightmap images from map.
        Returns dictionary of wx.Image/wx.Bitmap
        """
        from Core.dds_reader import DDSReader
        import zipfile
        
        images = {
            "overview": None,
            "heightmap": None
        }
        
        overview_data = None
        heightmap_data = None
        
        try:
            if is_zip:
                with zipfile.ZipFile(map_path, 'r') as zf:
                    # Search for overview.dds
                    for name in zf.namelist():
                        if name.lower().endswith("overview.dds"):
                            if log_func: log_func(_("Found overview:") + f" {name}")
                            # Extract to temporary buffer
                            overview_data = zf.read(name)
                            break
                            
                    # Search for heightmap
                    # Priority: infoLayer_dem.png > dem.png > heightmap.png
                    candidates = ["infolayer_dem.png", "dem.png", "heightmap.png"]
                    all_files = zf.namelist()
                    
                    for candidate in candidates:
                        for name in all_files:
                            if name.lower().endswith(candidate):
                                if log_func: log_func(_("Found heightmap:") + f" {name}")
                                heightmap_data = zf.read(name)
                                break
                        if heightmap_data: break
            else:
                # Folder structure
                # Recursive search for overview.dds
                for root, dirs, files in os.walk(map_path):
                    for file in files:
                        if file.lower() == "overview.dds":
                            full_path = os.path.join(root, file)
                            if log_func: log_func(_("Found overview:") + f" {full_path}")
                            with open(full_path, 'rb') as f:
                                overview_data = f.read()
                            break
                    if overview_data: break
                
                # Search for heightmap
                candidates = ["infolayer_dem.png", "dem.png", "heightmap.png"]
                for candidate in candidates:
                    for root, dirs, files in os.walk(map_path):
                        for file in files:
                            if file.lower() == candidate:
                                full_path = os.path.join(root, file)
                                if log_func: log_func(_("Found heightmap:") + f" {full_path}")
                                with open(full_path, 'rb') as f:
                                    heightmap_data = f.read()
                                break
                        if heightmap_data: break
                    if heightmap_data: break

            # Convert images
            if overview_data:
                # Save temp file for DDSReader (it expects a path currently)
                # TODO: Update DDSReader to accept bytes stream directly would be better,
                # but for now we write to temp
                import tempfile
                
                with tempfile.NamedTemporaryFile(suffix='.dds', delete=False) as tmp:
                    tmp.write(overview_data)
                    tmp_path = tmp.name
                
                try:
                    wx_img = DDSReader.read_dds(tmp_path)
                    if wx_img and wx_img.IsOk():
                        # FS22/FS25: Crop to center 50% and resize to 2048x2048
                        # (Java: getSubimage(w/4, h/4, w/2, h/2) then scale to 2048x2048)
                        w = wx_img.GetWidth()
                        h = wx_img.GetHeight()
                        crop_x = w // 4
                        crop_y = h // 4
                        crop_w = w // 2
                        crop_h = h // 2
                        
                        cropped = wx_img.GetSubImage(wx.Rect(crop_x, crop_y, crop_w, crop_h))
                        if cropped.IsOk():
                            # Resize to 2048x2048
                            resized = cropped.Scale(2048, 2048, wx.IMAGE_QUALITY_HIGH)
                            images["overview"] = resized
                            if log_func: log_func(_("Overview cropped and resized to 2048x2048"))
                        else:
                            images["overview"] = wx_img
                finally:
                    if os.path.exists(tmp_path):
                        os.unlink(tmp_path)
            
            if heightmap_data:
                import io
                stream = io.BytesIO(heightmap_data)
                wx_img = wx.Image(stream)
                if wx_img.IsOk():
                    images["heightmap"] = wx_img
                    
        except Exception as e:
            if log_func: log_func(f"Error extracting images: {e}")
            
        return images
