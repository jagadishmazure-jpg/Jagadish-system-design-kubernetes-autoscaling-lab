# Jagadish-system-design-kubernetes-autoscaling-lab

**Recruiter summary.** Kubernetes and autoscaling as tested, offline
code: declarative desired state (3 copies of a version) reconciled
forever — pods placed and spread across nodes, a crashed pod replaced,
pods rescheduled off a dead machine, a gradual v1-to-v2 rollout that
keeps the Service available, and an autoscaler driven by CPU, traffic,
queue depth, and schedule with minimum/maximum guardrails, anti-flap
cooldown, and the rule that idle is not crashed. Destructive actions
(scale to zero, delete, raise the maximum) sit behind a named-human
confirmation gate with bypass tests. One fictional scenario runs end
to end: the checkout service at fictional NorthHarvest. **23 tests, all
passing locally; standard library only, no real cluster, network, or
keys.** Every external system is a labelled deterministic stand-in.

## Test count

```text
23 tests
```

## Demo

```text
01 Declare: desired=3 x v1 actual={'replicas': 3, 'versions': ['v1'], 'nodes_used': ['node-a', 'node-b', 'node-c']} endpoints=checkout-1,checkout-2,checkout-3
02 Crash: checkout-1 crashed -> restarted crashed checkout-1; placed checkout-4 (v1) on node-a replicas_back_to=3
03 Machine loss: node-b died -> evicted checkout-2 from dead node node-b; placed checkout-5 (v1) on node-a nodes_now=node-a,node-c
04 Rollout v2: steps=6 versions=['v2'] healthy_endpoints=3
05 Autoscale: quiet 6->2 busy 3->6 viral 6->12 (max=12, min=2)
06 Gate: scale_to_zero without approval allowed=False reason=approval_missing: a named human must approve
07 Gate: with named approval allowed=True reason=approved by Priya Nair (platform_lead)
```

## What is modelled

- `kubescale/cluster.py` — desired vs actual, placement with spread,
  crash replacement, node-death rescheduling, gradual rollout,
  healthy-only Service endpoints, pending when no node is healthy.
- `kubescale/autoscale.py` — CPU target (70%), requests per second,
  queue depth, scheduled pre-scaling, min/max clamps, cooldown
  anti-flapping, crash-vs-idle separation.
- `kubescale/gate.py` — confirmation gate: missing approval, wrong
  role, and approval-for-a-different-action are all refused.
- `kubescale/scenario.py` — the NorthHarvest checkout story above.

## Run it

```bash
python3 scripts/demo.py
uv run --with pytest python -m pytest -q
python3 scripts/count_tests.py
```

## Honest limits

This is a teaching model, not a cluster. It does not run containers,
talk to any cloud, or replace managed Kubernetes (Azure Kubernetes
Service, Amazon EKS, Google Kubernetes Engine). Scheduling, networking,
and storage are simplified to the decisions a system designer must be
able to explain and test.

By Aventure Cloud.
