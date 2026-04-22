"""
Windows application launcher.
Finds and launches installed applications.
"""

import os
import subprocess
from pathlib import Path
from typing import Optional, List, Dict
import winreg

from src.utils.logger import get_logger

logger = get_logger(__name__)


class AppLauncher:
    """
    Windows application launcher.
    
    Features:
    - Launch apps by name
    - Search installed applications
    - Common app shortcuts
    """
    
    # Common Windows applications
        # Common Windows applications
    COMMON_APPS = {
        # Browsers
        "chrome": "chrome.exe",
        "google chrome": "chrome.exe",
        "firefox": "firefox.exe",
        "edge": "msedge.exe",
        "microsoft edge": "msedge.exe",
        "brave": "brave.exe",
        "opera": "opera.exe",
        
        # Office
        "word": "WINWORD.EXE",
        "microsoft word": "WINWORD.EXE",
        "excel": "EXCEL.EXE",
        "microsoft excel": "EXCEL.EXE",
        "powerpoint": "POWERPNT.EXE",
        "outlook": "OUTLOOK.EXE",
        
        # Development
        "vscode": "code.exe",
        "visual studio code": "code.exe",
        "code": "code.exe",
        "visual studio": "devenv.exe",
        "pycharm": "pycharm64.exe",
        "notepad++": "notepad++.exe",
        
        # Media
        "spotify": "Spotify.exe",
        "vlc": "vlc.exe",
        "photos": "Microsoft.Photos.exe",
        
        # System
        "notepad": "notepad.exe",
        "calculator": "calc.exe",
        "calc": "calc.exe",
        "cmd": "cmd.exe",
        "command prompt": "cmd.exe",
        "powershell": "powershell.exe",
        "task manager": "Taskmgr.exe",
        "control panel": "control.exe",
        "settings": "ms-settings:",
        
        # Communication
        "discord": "Discord.exe",
        "slack": "slack.exe",
        "teams": "Teams.exe",
        "microsoft teams": "Teams.exe",
        "zoom": "Zoom.exe",
        "whatsapp": "WhatsApp.exe",
    }
    
    
    def __init__(self):
        self._installed_apps: Dict[str, str] = {}
        self._scan_installed_apps()
        logger.info(f"AppLauncher initialized with {len(self._installed_apps)} apps")
    
    def _scan_installed_apps(self):
        """Scan Windows registry for installed applications."""
        registry_paths = [
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths"),
            (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"),
        ]
        
        for hkey, path in registry_paths:
            try:
                with winreg.OpenKey(hkey, path) as key:
                    i = 0
                    while True:
                        try:
                            app_name = winreg.EnumKey(key, i)
                            with winreg.OpenKey(key, app_name) as app_key:
                                app_path = winreg.QueryValue(app_key, None)
                                if app_path and os.path.exists(app_path):
                                    name_lower = Path(app_name).stem.lower()
                                    self._installed_apps[name_lower] = app_path
                        except OSError:
                            break
                        i += 1
            except Exception as e:
                logger.debug(f"Registry scan skipped: {e}")
        
        # Add Start Menu shortcuts
        start_menu_paths = [
            Path(os.environ.get('PROGRAMDATA', '')) / 'Microsoft' / 'Windows' / 'Start Menu' / 'Programs',
            Path(os.environ.get('APPDATA', '')) / 'Microsoft' / 'Windows' / 'Start Menu' / 'Programs'
        ]
        
        for start_path in start_menu_paths:
            if start_path.exists():
                for lnk in start_path.rglob('*.lnk'):
                    name_lower = lnk.stem.lower()
                    if name_lower not in self._installed_apps:
                        self._installed_apps[name_lower] = str(lnk)
    
    def launch(self, app_name: str) -> bool:
        """
        Launch an application by name.
        
        Args:
            app_name: Name of the application
            
        Returns:
            True if launched successfully, False otherwise
        """
        app_name_lower = app_name.lower().strip()
        
        logger.debug(f"Attempting to launch: '{app_name_lower}'")
        
        # Special handling for Chrome (common issue)
        if 'chrome' in app_name_lower:
            return self._launch_chrome()
        
        # Special handling for Notion
        if 'notion' in app_name_lower:
            return self._launch_notion()
        
        # Check common apps first
        if app_name_lower in self.COMMON_APPS:
            exe_name = self.COMMON_APPS[app_name_lower]
            return self._find_and_launch(exe_name, app_name_lower)
        
        # Check partial matches in common apps
        for common_name, exe_name in self.COMMON_APPS.items():
            if app_name_lower in common_name or common_name in app_name_lower:
                logger.info(f"Found partial match: '{common_name}' -> '{exe_name}'")
                return self._find_and_launch(exe_name, common_name)
        
        # Check installed apps
        if app_name_lower in self._installed_apps:
            return self._launch_process(self._installed_apps[app_name_lower])
        
        # Partial match search in installed apps
        matches = []
        for name, path in self._installed_apps.items():
            if app_name_lower in name:
                matches.append((name, path))
        
        if matches:
            best_match = min(matches, key=lambda x: len(x[0]))
            logger.info(f"Found partial match: {best_match[0]}")
            return self._launch_process(best_match[1])
        
        logger.warning(f"Application not found: {app_name}")
        return False
    
    def _launch_chrome(self) -> bool:
        """Special handler for Chrome."""
        # Common Chrome paths
        chrome_paths = [
            Path("C:/Program Files/Google/Chrome/Application/chrome.exe"),
            Path("C:/Program Files (x86)/Google/Chrome/Application/chrome.exe"),
            Path(os.environ.get('LOCALAPPDATA', '')) / 'Google' / 'Chrome' / 'Application' / 'chrome.exe',
            Path(os.environ.get('PROGRAMFILES', '')) / 'Google' / 'Chrome' / 'Application' / 'chrome.exe',
            Path(os.environ.get('PROGRAMFILES(X86)', '')) / 'Google' / 'Chrome' / 'Application' / 'chrome.exe',
        ]
        
        for path in chrome_paths:
            if path.exists():
                logger.info(f"Found Chrome at: {path}")
                return self._launch_process(str(path))
        
        # Try to find via registry
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, 
                               r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe") as key:
                chrome_path = winreg.QueryValue(key, None)
                if chrome_path and Path(chrome_path).exists():
                    return self._launch_process(chrome_path)
        except:
            pass
        
        logger.warning("Chrome not found in common locations")
        return False
    
    def _launch_notion(self) -> bool:
        """Special handler for Notion."""
        notion_paths = [
            Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs' / 'Notion' / 'Notion.exe',
            Path(os.environ.get('APPDATA', '')) / 'Notion' / 'Notion.exe',
        ]
        
        for path in notion_paths:
            if path.exists():
                logger.info(f"Found Notion at: {path}")
                return self._launch_process(str(path))
        
        logger.warning("Notion not found")
        return False
    
    def _find_and_launch(self, exe_name: str, app_display_name: str) -> bool:
        """Find executable and launch it."""
        import shutil
        
        # Try to find in PATH
        found = shutil.which(exe_name)
        if found:
            logger.info(f"Found '{exe_name}' in PATH: {found}")
            return self._launch_process(found)
        
        # Try common locations
        common_paths = [
            Path("C:/Program Files"),
            Path("C:/Program Files (x86)"),
            Path(os.environ.get('LOCALAPPDATA', '')),
            Path(os.environ.get('PROGRAMFILES', '')),
            Path(os.environ.get('PROGRAMFILES(X86)', '')),
        ]
        
        for base_path in common_paths:
            if base_path.exists():
                for found_path in base_path.rglob(exe_name):
                    logger.info(f"Found '{exe_name}' at: {found_path}")
                    return self._launch_process(str(found_path))
        
        logger.warning(f"Could not find '{exe_name}'")
        return False
    
    def _launch_process(self, path: str) -> bool:
        """
        Launch a process from path.
        
        Args:
            path: Path to executable or shortcut
            
        Returns:
            True if successful
        """
        try:
            if path.endswith('.lnk'):
                os.startfile(path)
            else:
                subprocess.Popen([path], shell=True, 
                               stdout=subprocess.DEVNULL, 
                               stderr=subprocess.DEVNULL)
            
            logger.info(f"Launched: {path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to launch {path}: {e}")
            return False
    
    def search_apps(self, query: str) -> List[str]:
        """
        Search for installed applications.
        
        Args:
            query: Search query
            
        Returns:
            List of matching app names
        """
        query_lower = query.lower()
        matches = []
        
        for name in self._installed_apps.keys():
            if query_lower in name:
                matches.append(name)
        
        return sorted(matches)[:10]
    
    def get_installed_apps(self) -> List[str]:
        """Get all installed application names."""
        return sorted(self._installed_apps.keys())


__all__ = ["AppLauncher"]