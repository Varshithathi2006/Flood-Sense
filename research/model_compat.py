"""Strict one-to-one SegFormer checkpoint key adapter (Transformers 5 → 4).
No parameters are discarded, synthesized or changed.
"""
import re

BLOCK={
    "layernorm_before":"layer_norm_1","layernorm_after":"layer_norm_2",
    "attention.q_proj":"attention.self.query","attention.k_proj":"attention.self.key",
    "attention.v_proj":"attention.self.value","attention.o_proj":"attention.output.dense",
    "attention.sequence_reduction.sequence_reduction":"attention.self.sr",
    "attention.sequence_reduction.layer_norm":"attention.self.layer_norm",
    "mlp.fc1":"mlp.dense1","mlp.fc2":"mlp.dense2","mlp.dwconv.dwconv":"mlp.dwconv.dwconv",
}

def v5_to_v4_key(key):
    m=re.fullmatch(r"segformer\.stages\.(\d+)\.patch_embeddings\.(.+)",key)
    if m:return f"segformer.encoder.patch_embeddings.{m[1]}.{m[2]}"
    m=re.fullmatch(r"segformer\.stages\.(\d+)\.layer_norm\.(.+)",key)
    if m:return f"segformer.encoder.layer_norm.{m[1]}.{m[2]}"
    m=re.fullmatch(r"segformer\.stages\.(\d+)\.blocks\.(\d+)\.(.+)\.(weight|bias)",key)
    if m:
        if m[3] not in BLOCK:raise ValueError(f"Unknown B2 parameter: {key}")
        return f"segformer.encoder.block.{m[1]}.{m[2]}.{BLOCK[m[3]]}.{m[4]}"
    if key.startswith("decode_head.linear_projections."):return key.replace("decode_head.linear_projections.","decode_head.linear_c.",1)
    return key

def load_exact_segformer_state(model,state):
    target=model.state_dict()
    if set(target)==set(state):
        remapped=state
    elif any(k.startswith("segformer.stages.") for k in state) and any(k.startswith("segformer.encoder.patch_embeddings.") for k in target):
        remapped={}
        for key,tensor in state.items():
            mapped=v5_to_v4_key(key)
            if mapped in remapped:raise ValueError(f"Duplicate mapped parameter: {mapped}")
            remapped[mapped]=tensor
    elif any(k.startswith("segformer.encoder.patch_embeddings.") for k in state) and any(k.startswith("segformer.stages.") for k in target):
        reverse={v5_to_v4_key(k):k for k in target}
        if len(reverse)!=len(target) or set(reverse)!=set(state):raise ValueError("No exact reverse parameter mapping")
        remapped={reverse[k]:v for k,v in state.items()}
    else:raise ValueError("Unrecognized SegFormer checkpoint layout")
    if set(remapped)!=set(target):raise ValueError("Checkpoint parameter coverage is not exact")
    for k,v in remapped.items():
        if v.shape!=target[k].shape:raise ValueError(f"Checkpoint shape mismatch: {k}")
    model.load_state_dict(remapped,strict=True)
