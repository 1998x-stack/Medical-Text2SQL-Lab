"""Response-mean clipped GRPO surrogate with sampled k3 KL.

Old/reference log probabilities are immutable, one value per generated token.
No prompt or padding tokens enter this function.
"""
def response_loss(current,old,reference,advantage,epsilon,beta):
    import torch
    if current.ndim!=1 or current.numel()==0 or current.shape!=old.shape or current.shape!=reference.shape: raise ValueError("bad logprob shape")
    if old.requires_grad or reference.requires_grad: raise ValueError("old/reference must be detached")
    logratio=current-old
    ratio=logratio.exp()
    clipped=ratio.clamp(1-epsilon,1+epsilon)
    surrogate=torch.minimum(ratio*advantage,clipped*advantage)
    delta=reference-current
    kl=torch.expm1(delta)-delta
    loss=(-surrogate+beta*kl).mean()
    if not torch.isfinite(loss): raise RuntimeError("nonfinite GRPO loss")
    return loss,{"kl":float(kl.detach().mean()),"clip_fraction":float(((ratio!=clipped)&(clipped*advantage<ratio*advantage)).float().mean()),"mean_ratio":float(ratio.detach().mean())}
