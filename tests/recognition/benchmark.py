from pathlib import Path
import hashlib, json
import numpy as np
from PIL import Image, ImageOps
import tensorflow as tf

root = Path(__file__).resolve().parents[2]
model = root / "models/fungi/fungi_int8.tflite"
labels = (root / "models/fungi/labels.txt").read_text(encoding="utf-8-sig").splitlines()
labels = [x.strip() for x in labels if x.strip()]
engine = tf.lite.Interpreter(model_path=str(model))
engine.allocate_tensors()
inp, out = engine.get_input_details()[0], engine.get_output_details()[0]
assert tuple(inp["shape"]) == (1,160,160,3), inp
assert int(np.prod(out["shape"])) == len(labels), out
target = next(i for i,x in enumerate(labels) if x.lower().startswith("boletus edulis"))
print("MODEL", hashlib.sha256(model.read_bytes()).hexdigest())
for d in (inp,out):
    print("TENSOR", d)
folder = Path(__file__).parent / "photos"
photos = sorted(p for p in folder.glob("*") if p.suffix.lower() in (".png",".jpg",".jpeg"))
if not photos:
    raise RuntimeError("Upload test photos to tests/recognition/photos first")
report = []
for p in photos:
    im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
    fit = Image.new("RGB",(160,160),(128,128,128))
    small = ImageOps.contain(im,(160,160),Image.Resampling.BILINEAR)
    fit.paste(small,((160-small.width)//2,(160-small.height)//2))
    variants = {"crop":ImageOps.fit(im,(160,160),Image.Resampling.BILINEAR),
                "fit":fit,"stretch":im.resize((160,160),Image.Resampling.BILINEAR)}
    for mode,img in variants.items():
        rgb = np.asarray(img,dtype=np.float32)[None,...]
        scale,zero = inp["quantization"]
        for preprocessing,values in (("raw_rgb",rgb),("normalized_0_1",rgb/255),("normalized_minus1_1",rgb/127.5-1)):
            dtype=inp["dtype"]
            if np.issubdtype(dtype,np.integer):
                limits=np.iinfo(dtype)
                q=np.rint(values/scale+zero) if scale else np.rint(values)
                arr=np.clip(q,limits.min,limits.max).astype(dtype)
            else:
                arr=values.astype(dtype)
            engine.set_tensor(inp["index"],arr)
            engine.invoke()
            raw=engine.get_tensor(out["index"]).reshape(-1)
            os,oz=out["quantization"]
            scores=(raw.astype(float)-oz)*os if os else raw.astype(float)
            order=np.argsort(-scores,kind="stable")
            row={"photo":p.name,"mode":mode,"preprocessing":preprocessing,"target_raw":float(raw[target]),"target_score":float(scores[target]),"target_rank_min":int(1+np.sum(scores>scores[target])),"target_rank_max":int(np.sum(scores>=scores[target])),"raw_sum":float(raw.sum()),"top10":[[labels[i],float(raw[i]),float(scores[i])] for i in order[:10]]}
            report.append(row)
            print(json.dumps(row,ensure_ascii=False))
Path("recognition-report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False))
