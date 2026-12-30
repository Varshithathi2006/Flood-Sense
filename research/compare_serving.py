"""Compare legacy chat resizing, aspect-preserving B2 and flip averaging."""
import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image
from research.data import pairs, read_mask, confusion, scores
from research.onnx_runtime import predict

def evaluate(root, split, shard, shards):
    matrices = {k: np.zeros((10,10), dtype=np.int64) for k in ('legacy','native','flip')}
    for path, label in pairs(root,split)[shard::shards]:
        image = Image.open(path).convert('RGB')
        gt = read_mask(label)
        old = predict(image.resize((512,512), Image.Resampling.BILINEAR),'b2').argmax(0)
        old = Image.fromarray(old.astype('uint8')).resize(image.size,Image.Resampling.NEAREST)
        p = predict(image,'b2')
        q = predict(image.transpose(Image.Transpose.FLIP_LEFT_RIGHT),'b2')[:,:,::-1]
        for k, pred in [('legacy',old),('native',p.argmax(0)),('flip',(p+q).argmax(0))]:
            matrices[k] += confusion(pred,gt)
    return {k:v.tolist() for k,v in matrices.items()}

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root')
    parser.add_argument('--split',default='test',choices=['test','val'])
    parser.add_argument('--workers',type=int,default=1)
    args = parser.parse_args()
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(args.workers) as pool:
        jobs = [pool.submit(evaluate,args.root,args.split,i,args.workers) for i in range(args.workers)]
        results = [job.result() for job in jobs]
    print(json.dumps({k:scores(np.sum([r[k] for r in results],axis=0)) for k in results[0]},indent=2))
