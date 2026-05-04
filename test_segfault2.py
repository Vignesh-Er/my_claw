import asyncio
from src.main import main, setup_logging

async def dummy_main():
    print("Running dummy main")
    await asyncio.sleep(0.1)

print("Running asyncio")
asyncio.run(dummy_main())

print("Launching GUI")
from src.ui.gui import launch_gui
launch_gui()
print("Done")
