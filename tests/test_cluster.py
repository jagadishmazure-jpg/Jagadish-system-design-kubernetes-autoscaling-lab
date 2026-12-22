from kubescale.cluster import Cluster


def make(replicas=3, version="v1"):
    c = Cluster(nodes=["node-a", "node-b", "node-c"],
                desired_replicas=replicas, desired_version=version)
    c.reconcile()
    return c


def test_declare_three_copies_places_three():
    c = make()
    assert len(c.pods) == 3
    assert c.actual()["versions"] == ["v1"]


def test_pods_spread_across_nodes():
    c = make()
    assert len({p.node for p in c.pods}) == 3


def test_crash_is_replaced_by_reconcile():
    c = make()
    victim = c.pods[0].name
    assert c.crash_pod(victim)
    c.reconcile()
    assert len(c.pods) == 3
    assert victim not in [p.name for p in c.pods]


def test_service_endpoints_exclude_crashed_pod():
    c = make()
    c.crash_pod(c.pods[0].name)
    assert len(c.service_endpoints()) == 2


def test_node_death_reschedules_pods():
    c = make()
    c.kill_node("node-a")
    c.reconcile()
    assert len(c.pods) == 3
    assert all(p.node != "node-a" for p in c.pods)


def test_no_healthy_node_reports_pending():
    c = Cluster(nodes=["only"], desired_replicas=2)
    c.kill_node("only")
    actions = c.reconcile()
    assert any("pending" in a for a in actions)
    assert c.pods == []


def test_scale_down_removes_extras():
    c = make(replicas=4)
    c.desired_replicas = 2
    c.reconcile()
    assert len(c.pods) == 2


def test_rollout_replaces_all_pods_with_v2():
    c = make()
    c.rollout("v2", max_unavailable=1)
    assert c.actual()["versions"] == ["v2"]
    assert len(c.pods) == 3


def test_rollout_keeps_service_available():
    c = make()
    steps = c.rollout("v2", max_unavailable=1)
    assert len(c.service_endpoints()) == 3
    assert any("terminated" in s for s in steps)


def test_reconcile_is_idempotent_when_matched():
    c = make()
    assert c.reconcile() == []
