import sys, os
if len(sys.argv) > 1 and sys.argv[1] == "--gui":
    print("Launching GUI")
    from src.ui.gui import launch_gui
    launch_gui()
    print("Done")
else:
    import asyncio
    async def dummy():
        print("Running dummy async")
        await asyncio.sleep(0.1)
    asyncio.run(dummy())
    print("Execing")
    os.execv(sys.executable, [sys.executable, "test_execv.py", "--gui"])
