"""Bundle the optional, pinned MiniLM runtime only for the static preview."""
from hashlib import sha256
from pathlib import Path
from shutil import copyfile
import subprocess
import sys

HERE = Path(__file__).resolve().parent
REVISION = "2c4055b12046f11709e9df2c122e59ffbdc2f900"
MODEL = f"https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/resolve/{REVISION}"
ORT = "https://raw.githubusercontent.com/microsoft/onnxruntime/v1.31.1"
DOWNLOADS = {
    "model_int8.onnx": (f"{MODEL}/onnx/model_int8.onnx", "d6ea442ff6a891daefed7c83b2f596fc5dc66bf697e4d006236f64f34bbcf4c8"),
    "tokenizer.json": (f"{MODEL}/tokenizer.json", "b60b6b43406a48bf3638526314f3d232d97058bc93472ff2de930d43686fa441"),
    "tokenizer_config.json": (f"{MODEL}/tokenizer_config.json", "3f5961b9ac86288cccdb97f32fb848d6187c78e1603958c53f3ea1f296b7d8a2"),
    "LICENSE-onnx.txt": (f"{ORT}/LICENSE", "2f07c72751aed99790b8a4869cf2311df85a860b22ded05fa22803587a48922c"),
    "ThirdPartyNotices.txt": (f"{ORT}/ThirdPartyNotices.txt", "143764b952fdb1a7c69ce653bfba74a7744d6a8a573bfb73e235fba356c83de3"),
}


def assemble(dest, cache=None):
    dest.mkdir()
    modules = HERE / "node_modules"
    for filename in ("ort.wasm.min.mjs", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm"):
        copyfile(modules / "onnxruntime-web/dist" / filename, dest / filename)
    tokenizer = modules / "@huggingface/tokenizers"
    copyfile(tokenizer / "dist/tokenizers.min.mjs", dest / "tokenizers.min.mjs")
    copyfile(tokenizer / "LICENSE", dest / "Apache-2.0.txt")
    for filename in ("inference.mjs", "search.mjs", "NOTICE.txt"):
        copyfile(HERE / filename, dest / filename)
    for filename, (url, checksum) in DOWNLOADS.items():
        path = dest / filename
        if cache is None:
            subprocess.run(["curl", "--proto", "=https", "--retry", "3", "--max-time", "180",
                            "-fsSL", url, "-o", str(path)], check=True)
        else:
            copyfile(cache / filename, path)
        if sha256(path.read_bytes()).hexdigest() != checksum:
            raise ValueError(f"Unexpected {filename}")


if __name__ == "__main__":
    assemble(Path(sys.argv[1]) / "ai")
