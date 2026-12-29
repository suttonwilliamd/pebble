"""Fixed deterministic synthetic bytes. No filesystem or native commands."""
import hashlib
FIXTURE_PATHS=("README.md","assets/harbor-light.bin","src/scene.txt","tests/scene.txt","z/large-asset.bin")
def values(revision):
    if revision not in (0,1):raise ValueError("fixture has exactly two revisions")
    binary=bytearray((i*17+3)%256 for i in range(16384))
    if revision:binary[4096:4104]=b"\x00\xf1\x02\xff\x11\x22\x33\x80"
    large=bytearray((i*13+7)%256 for i in range(81920))
    if revision:large[10000:10004]=b"\x00\xff\x00\xff"
    return {"z/large-asset.bin":bytes(large),"README.md":b"# Northstar\nSynthetic read-only Studio fixture. No real user data.\n",
            "assets/harbor-light.bin":bytes(binary),
            "src/scene.txt":b"light_factor=0.60\n" if revision==0 else b"light_factor=0.80\n<script>sample text only</script>\n",
            "tests/scene.txt":b"expect light_factor <= 1\n" if revision==0 else b"expect 0 <= light_factor <= 1\n"}
def meta(data):return {"byte_length":len(data),"sha256":hashlib.sha256(data).hexdigest()}
def expected_at(revision):return {p:meta(data) for p,data in values(revision).items()}
