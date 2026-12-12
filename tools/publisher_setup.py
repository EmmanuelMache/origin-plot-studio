"""
Publisher setup for Origin Plot Studio - done ONCE, by the owner, on his own Windows PC (tools/Publisher_Setup.bat).

A window with two steps. It makes the release signing key ON THIS COMPUTER (the private key never leaves it except into
the GitHub secret you paste it into), writes the PUBLIC line for origin_plot_app/update_trust.py to the Desktop, and
opens the GitHub page where the secret is stored. A key that exists already is reused, never replaced: replacing it
would stop installed copies from accepting updates.
"""
import datetime
import os
import sys
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.append(HERE)

REPO = "EmmanuelMache/origin-plot-studio"
KEY_FILE = os.path.join(os.path.expanduser("~"), "OriginPlotStudio_signing_key.pem")
DESKTOP = os.path.join(os.path.expanduser("~"), "Desktop")
SECRET_NAME = "OPS_RELEASE_SIGNING_KEY"
SECRET_PAGE = f"https://github.com/{REPO}/settings/secrets/actions/new"


def key_id(year=None):
    return "ops-release-%sa" % (year or datetime.date.today().year)


def get_or_make_key(path=KEY_FILE):
    """(pem text, line for update_trust.py, made_now). An existing key file is read, never overwritten."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    import sign_release as sr
    path = os.path.abspath(path)
    made = False
    if os.path.exists(path):
        pem = open(path, "rb").read()
        key = serialization.load_pem_private_key(pem, password=None)
        kid = open(path + ".id", encoding="ascii").read().strip() if os.path.exists(path + ".id") else key_id()
    else:
        if os.path.commonpath([path, ROOT]) == ROOT:
            raise ValueError("The key must not be saved inside the program or repository folder.")
        key = Ed25519PrivateKey.generate()
        pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(pem)
        kid = key_id()
        with open(path + ".id", "w", encoding="ascii") as fh:
            fh.write(kid + "\n")
        made = True
    return pem.decode("ascii"), '"%s": "%s",' % (kid, sr.public_b64(key)), made


def main():
    import tkinter as tk
    from tkinter import messagebox
    root = tk.Tk()
    root.title("Origin Plot Studio - publisher setup (once)")
    root.geometry("640x430")
    state = {"pem": None}
    tk.Label(root, text="Publisher setup - Origin Plot Studio", font=("Segoe UI", 15, "bold"), fg="#0f766e").pack(
        anchor="w", padx=16, pady=(12, 0))
    tk.Label(root, text="Two steps, once. Sign in to github.com in your browser first.", font=("Segoe UI", 10),
             fg="#555").pack(anchor="w", padx=16, pady=(0, 8))
    done = {}

    def mark(n):
        done[n].config(text="✓ done", fg="#15803d")

    def act(what, n):
        try:
            if what == "key":
                pem, line, made = get_or_make_key()
                state["pem"] = pem
                out = os.path.join(DESKTOP if os.path.isdir(DESKTOP) else os.path.expanduser("~"),
                                   "OriginPlotStudio_public_key.txt")
                with open(out, "w", encoding="utf-8") as fh:
                    fh.write(line + "\n")
                mark(n)
                messagebox.showinfo("Your key", ("Your key was made." if made else "You already had a key: it is used.")
                                    + "\n\nSend this line to Claude (also saved as %s):\n\n%s" % (out, line), parent=root)
            elif what == "secret":
                if not state["pem"]:
                    if not os.path.exists(KEY_FILE):
                        messagebox.showwarning("Step 2", "Do step 1 first.", parent=root); return
                    state["pem"] = open(KEY_FILE, encoding="ascii").read()
                root.clipboard_clear(); root.clipboard_append(state["pem"]); root.update()
                webbrowser.open(SECRET_PAGE)
            elif what == "clear":
                root.clipboard_clear(); root.clipboard_append(" "); root.update(); mark(n)
        except Exception as e:
            messagebox.showerror("Publisher setup", str(e), parent=root)

    steps = [
        ("1. Make your Origin signing key",
         "Click the button. The key is made and saved on this computer only (OriginPlotStudio_signing_key.pem in your "
         "user folder - keep a copy with your Cite Studio key). A file OriginPlotStudio_public_key.txt is put on your "
         "Desktop: send its line to Claude (the public half, safe to share).",
         [("Make my key", "key")]),
        ("2. Give the key to GitHub (it signs each release)",
         "Click the button: the key is copied and GitHub's \"New secret\" page opens. In \"Name\" type %s. Click in "
         "the \"Secret\" box, press Ctrl+V, then click \"Add secret\". Then click \"Clear the copied key\"." % SECRET_NAME,
         [("Copy the key and open GitHub", "secret"), ("Clear the copied key", "clear")]),
    ]
    for n, (title, text, buttons) in enumerate(steps):
        fr = tk.Frame(root, padx=16, pady=8, highlightthickness=1, highlightbackground="#ddd")
        fr.pack(fill="x", padx=12, pady=4)
        top = tk.Frame(fr); top.pack(fill="x")
        tk.Label(top, text=title, font=("Segoe UI", 11, "bold"), anchor="w").pack(side="left")
        done[n] = tk.Label(top, text="", font=("Segoe UI", 10)); done[n].pack(side="right")
        tk.Label(fr, text=text, wraplength=580, justify="left", anchor="w", font=("Segoe UI", 9)).pack(fill="x", pady=4)
        row = tk.Frame(fr); row.pack(anchor="w")
        for label, what in buttons:
            tk.Button(row, text=label, command=lambda w=what, n=n: act(w, n)).pack(side="left", padx=(0, 6))
    tk.Label(root, text='When both show ✓, tell Claude "origin setup done" and send the line from step 1.',
             font=("Segoe UI", 10, "bold"), fg="#0f766e").pack(anchor="w", padx=16, pady=10)

    def close():
        try:
            if state["pem"] and root.clipboard_get() == state["pem"]:
                root.clipboard_clear(); root.clipboard_append(" ")      # never leave the key on the clipboard
        except Exception:
            pass
        root.destroy()
    root.protocol("WM_DELETE_WINDOW", close)
    root.mainloop()


if __name__ == "__main__":
    try:
        import cryptography  # noqa: F401
    except ImportError:
        import tkinter.messagebox as mb
        mb.showerror("Publisher setup", "A helper is missing. Run origin_plot_app\\Setup.bat once, then try again.")
        sys.exit(1)
    main()
