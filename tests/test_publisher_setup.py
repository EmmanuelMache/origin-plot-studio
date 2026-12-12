"""tools/publisher_setup.py: the owner's one-time key setup. The key is made once and never replaced, only its public
half is shown, and it is never written inside the repository."""
import base64, json, os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, os.path.join(ROOT, "origin_plot_app"))
import publisher_setup as ps
N = [0, 0]
def check(name, cond, info=""):
    N[0 if cond else 1] += 1; print(("PASS  " if cond else "FAIL  ") + name + (f"   [{info}]" if info != "" else ""))
d = tempfile.mkdtemp(prefix="ops_pubsetup_"); k = os.path.join(d, "k.pem")
pem, line, made = ps.get_or_make_key(k)
check("a key is made in the place given, with a line for update_trust.py", made and os.path.exists(k) and "PRIVATE KEY" in pem and line.startswith('"ops-release-'))
kid, pub = json.loads("{" + line.rstrip(",") + "}").popitem()
check("... the line holds the key id and a 32-byte PUBLIC key only", len(base64.b64decode(pub, validate=True)) == 32 and "PRIVATE" not in line)
pem2, line2, made2 = ps.get_or_make_key(k)
check("an existing key is reused, never replaced", not made2 and pem2 == pem and line2 == line)
try: ps.get_or_make_key(os.path.join(ROOT, "inside.pem")); refused = False
except ValueError: refused = True
check("it refuses to write a key inside the repository", refused and not os.path.exists(os.path.join(ROOT, "inside.pem")))
check("the secret it helps to store is the one the release job reads", ps.SECRET_NAME == "OPS_RELEASE_SIGNING_KEY" and ps.SECRET_PAGE.endswith("/origin-plot-studio/settings/secrets/actions/new"))
print(f"\n{N[0]} passed, {N[1]} failed"); sys.exit(1 if N[1] else 0)
