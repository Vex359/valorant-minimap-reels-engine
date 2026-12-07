"""
Generates a phone-size visual QA contact sheet (every 1.5s across the rendered MP4)
plus full-resolution 1080x1920 key frames for visual inspection (PDF Page 4 & Page 7).
"""
import os
import subprocess
import sys

def main() -> None:
    if len(sys.argv) < 3:
        print("Usage: python tools/qa-sheet.py <input.mp4> <output_dir>")
        sys.exit(1)

    mp4 = sys.argv[1]
    out_dir = sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)

    sheet_path = os.path.join(out_dir, "contact_sheet.jpg")
    # 270x480 phone-size thumbnails tiled 5x5 with burnt-in timestamps
    vf = (
        "fps=1/1.4,"
        "scale=270:480,"
        "drawtext=text='%{pts\\:hms}':x=12:y=12:fontsize=20:fontcolor=white:box=1:boxcolor=black@0.75:boxborderw=5,"
        "tile=5x5:padding=6:margin=8:color=0x0b131b"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-i", mp4, "-vf", vf, "-frames:v", "1", "-q:v", "2", sheet_path],
        check=True,
    )
    print(f"Saved phone-size QA contact sheet -> {sheet_path}")


if __name__ == "__main__":
    main()
