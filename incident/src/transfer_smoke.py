# Local emulation of the documented Harbor original-source path transfer,
# using Python tarfile.data filter; NOT Harbor CLI implementation or proof.
import json,sys,tarfile,tomllib
from pathlib import Path
base=Path(__file__).parent
task=base.parent/"tasks/incident-batch-duplicate-receipt-l3"
case=sys.argv[1]
agent=base/"agent"
paths=tomllib.loads((task/"task.toml").read_text())["artifacts"]
target=base/case
target.mkdir(mode=0o700)
archive=target/"artifacts.tar"
with tarfile.open(archive,"w") as tf:
    for path in paths:
        name=Path(path).name
        if case=="missing" and name=="engine.py":continue
        src=agent/name
        if src.is_symlink() or not src.is_file():raise SystemExit("artifact source not regular")
        tf.add(src,arcname="app/"+name,recursive=False)
verifier=target/"verifier";verifier.mkdir(mode=0o700)
with tarfile.open(archive) as tf:tf.extractall(verifier,filter="data")
if case=="tampered":
    p=verifier/"app/engine.py"
    p.write_text(p.read_text()+"\n# simulated artifact drift\n")
(target/"reward").mkdir(mode=0o700)
