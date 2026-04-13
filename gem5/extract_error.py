import os

try:
    with open('/tmp/gem5_build11.log', 'r') as f:
        lines = f.readlines()
        
    for i, line in enumerate(lines):
        if 'error:' in line.lower() or 'error 1' in line.lower():
            start = max(0, i - 10)
            end = min(len(lines), i + 20)
            print("".join(lines[start:end]))
            break
except Exception as e:
    print(f"Failed to read log: {e}")
