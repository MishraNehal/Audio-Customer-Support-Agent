import os

# ==== CONFIG ====
PROJECT_FOLDER = r"C:\Users\nehal\Downloads\audio_support_agent\audio_support_agent"   # change this
OUTPUT_FILE = "Zangoh_full_code_dump.txt"

ALLOWED_EXTENSIONS = {
    ".py", ".js", ".ts", ".tsx", ".json",
    ".md", ".txt", ".html", ".css", ".env.example"
}

IGNORE_FOLDERS = {
    "venv", "env", "__pycache__", ".git",
    "node_modules", ".next", "dist", "build"
}

# ==== FUNCTION ====
def should_ignore(path):
    for folder in IGNORE_FOLDERS:
        if folder in path.split(os.sep):
            return True
    return False

with open(OUTPUT_FILE, "w", encoding="utf-8") as outfile:

    for root, dirs, files in os.walk(PROJECT_FOLDER):
        dirs[:] = [d for d in dirs if d not in IGNORE_FOLDERS]

        for file in files:
            filepath = os.path.join(root, file)

            if should_ignore(filepath):
                continue

            ext = os.path.splitext(file)[1]

            if ext in ALLOWED_EXTENSIONS or file == "requirements.txt":

                relative_path = os.path.relpath(filepath, PROJECT_FOLDER)

                outfile.write("\n" + "="*80 + "\n")
                outfile.write(f"FILE: {relative_path}\n")
                outfile.write("="*80 + "\n\n")

                try:
                    with open(filepath, "r", encoding="utf-8") as f:
                        outfile.write(f.read())
                except Exception as e:
                    outfile.write(f"[Could not read file: {e}]")

                outfile.write("\n\n")

print(f"Done! Output saved as {OUTPUT_FILE}")