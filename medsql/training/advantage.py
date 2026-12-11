"""Population-std group relative advantage; invalid groups never reach loss."""
import math

def advantages(rewards,epsilon=1e-6):
    if len(rewards)<2 or any(type(x) not in (int,float) or not math.isfinite(x) for x in rewards): raise ValueError("invalid group reward")
    if not math.isfinite(epsilon) or epsilon<=0: raise ValueError("invalid epsilon")
    mean=math.fsum(rewards)/len(rewards)
    std=math.sqrt(math.fsum((x-mean)**2 for x in rewards)/len(rewards))
    return ([0.0]*len(rewards) if std<=epsilon else [(x-mean)/(std+epsilon) for x in rewards]),mean,std

def group_statistics(scores,epsilon):
    if len(scores)<2 or any(not s["valid"] for s in scores): raise RuntimeError("invalid reward group; no optimizer update")
    values=[s["reward"] for s in scores]
    adv,mean,std=advantages(values,epsilon)
    exact=sum(bool(s["exact"]) for s in scores)
    return {"advantages":adv,"mean_reward":mean,"reward_std":std,"exact_count":exact,"mixed_exact":0<exact<len(scores),"zero_variance":std<=epsilon,"proxy_only_variance":std>epsilon and exact in (0,len(scores))}
