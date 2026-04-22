"""
Test system control capabilities.
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.capabilities.system.system_manager import SystemManager, SystemAction
from src.utils.logger import get_logger

logger = get_logger(__name__)


async def test_system():
    """Test system control features."""
    print("\n🖥️ System Control Test\n")
    print("=" * 50)
    
    manager = SystemManager()
    
    # Test volume
    print("\n🔊 Volume Control")
    print(f"  Current volume: {manager.volume.get_volume():.0%}")
    
    print("  Volume down 10%...")
    await manager.execute(SystemAction.VOLUME_DOWN, step=0.1)
    await asyncio.sleep(0.5)
    
    print("  Volume up 10%...")
    await manager.execute(SystemAction.VOLUME_UP, step=0.1)
    await asyncio.sleep(0.5)
    
    # Test media
    print("\n🎵 Media Control")
    print("  Play/Pause (if media is playing)")
    await manager.execute(SystemAction.MEDIA_PLAY_PAUSE)
    
    # Test brightness
    if manager.brightness.is_available():
        print(f"\n☀️ Brightness Control")
        print(f"  Current brightness: {manager.brightness.get_brightness()}%")
    
    # Test apps
    print("\n📱 App Launcher")
    apps = manager.apps.search_apps("note")
    print(f"  Apps matching 'note': {apps[:3]}")
    
    # Test mouse
    print("\n🖱️ Mouse Control")
    pos = manager.input.get_position()
    print(f"  Current mouse position: {pos}")
    
    print("\n" + "=" * 50)
    print("\n✅ System control test complete!")


if __name__ == "__main__":
    asyncio.run(test_system())