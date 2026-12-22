"""NorthHarvest (fictional) checkout: declare, crash, move, roll out, scale."""
from .cluster import Cluster
from .autoscale import Autoscaler
from .gate import check_gate


def run_scenario():
    lines = []
    cluster = Cluster(nodes=["node-a", "node-b", "node-c"],
                      desired_replicas=3, desired_version="v1")
    cluster.reconcile()
    lines.append(f"01 Declare: desired=3 x v1 actual={cluster.actual()} "
                 f"endpoints={','.join(cluster.service_endpoints())}")

    victim = cluster.pods[0].name
    cluster.crash_pod(victim)
    actions = cluster.reconcile()
    lines.append(f"02 Crash: {victim} crashed -> {'; '.join(actions)} "
                 f"replicas_back_to={len(cluster.pods)}")

    busy_node = cluster.pods[0].node
    cluster.kill_node(busy_node)
    actions = cluster.reconcile()
    lines.append(f"03 Machine loss: {busy_node} died -> {'; '.join(actions)} "
                 f"nodes_now={','.join(cluster.actual()['nodes_used'])}")

    cluster.nodes.append("node-d")  # replacement capacity joins
    steps = cluster.rollout("v2", max_unavailable=1)
    lines.append(f"04 Rollout v2: steps={len(steps)} versions={cluster.actual()['versions']} "
                 f"healthy_endpoints={len(cluster.service_endpoints())}")

    scaler = Autoscaler(min_replicas=2, max_replicas=12)
    quiet, why_q = scaler.decide(current=6, tick=10, cpu_percent=8, rps=60)
    busy, why_b = scaler.decide(current=3, tick=20, cpu_percent=95, rps=520)
    viral, why_v = scaler.decide(current=6, tick=30, cpu_percent=140, rps=4000,
                                 queue_depth=900)
    lines.append(f"05 Autoscale: quiet 6->{quiet} busy 3->{busy} viral 6->{viral} "
                 f"(max=12, min=2)")

    allowed, reason = check_gate("scale_to_zero")
    lines.append(f"06 Gate: scale_to_zero without approval allowed={allowed} reason={reason}")
    allowed2, reason2 = check_gate("scale_to_zero", approver="Priya Nair",
                                   role="platform_lead",
                                   approved_action="scale_to_zero")
    lines.append(f"07 Gate: with named approval allowed={allowed2} reason={reason2}")
    return lines


if __name__ == "__main__":
    for line in run_scenario():
        print(line)
