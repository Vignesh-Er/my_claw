import sys
import traceback
def trace_calls(frame, event, arg):
    if event == 'call':
        func_name = frame.f_code.co_name
        file_name = frame.f_code.co_filename
        if 'gui.py' in file_name:
            print(f"Calling: {func_name} at {file_name}:{frame.f_lineno}")
    return trace_calls

sys.settrace(trace_calls)

from src.ui.gui import MyClawApp
print("Instantiating MyClawApp...")
try:
    app = MyClawApp()
    print("Updating...")
    app.update()
    print("Done")
except Exception as e:
    print(e)
