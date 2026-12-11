"""Numerical reference and gradient assertions for GRPO."""
import math

def check():
    import torch
    from .grpo_loss import response_loss
    for adv in (-1.3,1.3):
        current=torch.tensor([-.2,-1.4,-.8],requires_grad=True)
        old=torch.tensor([-.6,-1.,-.8]); ref=torch.tensor([-.7,-1.2,-.8])
        loss,stats=response_loss(current,old,ref,adv,.2,.01)
        expected=[]
        for p,o,r in zip(current.tolist(),old.tolist(),ref.tolist()):
            ratio=math.exp(p-o); clipped=min(1.2,max(.8,ratio)); d=r-p
            expected.append(-min(ratio*adv,clipped*adv)+.01*(math.exp(d)-d-1))
        assert abs(float(loss.detach())-sum(expected)/3)<1e-6
        loss.backward()
        assert torch.isfinite(current.grad).all() and stats["kl"]>=0
    p=torch.tensor([-.5],requires_grad=True)
    loss,_=response_loss(p,p.detach(),p.detach(),1.,.2,.01)
    loss.backward()
    assert abs(float(p.grad)+1)<1e-6
    print("GRPO numerical loss and gradient reference passed")
if __name__=="__main__": check()
