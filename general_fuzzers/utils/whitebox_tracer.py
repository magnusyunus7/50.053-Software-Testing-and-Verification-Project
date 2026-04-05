import sys

def make_tracer(target_file):
    covered_lines = set()
    
    def tracer(frame, event, arg):
        if event == "line":
            if frame.f_code.co_filename == target_file:
                covered_lines.add(frame.f_lineno)
        return tracer
    
    return tracer, covered_lines