from kubescale.autoscale import Autoscaler
from kubescale.gate import check_gate
from kubescale.scenario import run_scenario


def test_quiet_scales_down_to_minimum_not_zero():
    s = Autoscaler(min_replicas=2, max_replicas=12)
    new, why = s.decide(current=6, tick=1, cpu_percent=5, rps=40)
    assert new == 2
    assert "idle is healthy" in why


def test_busy_cpu_scales_up():
    s = Autoscaler(min_replicas=2, max_replicas=12)
    new, _ = s.decide(current=3, tick=1, cpu_percent=95, rps=520)
    assert new >= 5


def test_queue_depth_scales_workers():
    s = Autoscaler(min_replicas=1, max_replicas=20, queue_per_pod=50)
    new, _ = s.decide(current=2, tick=1, queue_depth=400)
    assert new == 8


def test_viral_hits_maximum_and_warns():
    s = Autoscaler(min_replicas=2, max_replicas=12)
    new, why = s.decide(current=6, tick=1, cpu_percent=140, rps=4000)
    assert new == 12
    assert "maximum" in why


def test_schedule_pre_scales_for_known_peak():
    s = Autoscaler(min_replicas=2, max_replicas=12)
    new, _ = s.decide(current=2, tick=1, cpu_percent=20, scheduled_min=8)
    assert new == 8


def test_crash_is_not_treated_as_idle_or_load():
    s = Autoscaler(min_replicas=2, max_replicas=12)
    new, why = s.decide(current=3, tick=1, crashed_pods=1)
    assert new == 3
    assert "replaced, not scaled" in why


def test_cooldown_prevents_flapping():
    s = Autoscaler(min_replicas=2, max_replicas=12, cooldown_ticks=3)
    up, _ = s.decide(current=3, tick=10, cpu_percent=95, rps=520)
    held, why = s.decide(current=up, tick=11, cpu_percent=5, rps=40)
    assert held == up
    assert "cooldown" in why


def test_no_change_when_within_target():
    s = Autoscaler(min_replicas=2, max_replicas=12)
    new, why = s.decide(current=4, tick=1, cpu_percent=70, rps=400)
    assert new == 4


def test_gate_blocks_scale_to_zero_without_approval():
    allowed, reason = check_gate("scale_to_zero")
    assert not allowed and "approval_missing" in reason


def test_gate_blocks_wrong_role():
    allowed, reason = check_gate("delete_deployment", approver="Sam",
                                 role="intern", approved_action="delete_deployment")
    assert not allowed and "role_not_allowed" in reason


def test_gate_blocks_approval_for_other_action():
    allowed, reason = check_gate("scale_to_zero", approver="Priya Nair",
                                 role="platform_lead",
                                 approved_action="raise_max_replicas")
    assert not allowed and "approval_mismatch" in reason


def test_gate_allows_named_approval_and_routine_actions():
    allowed, _ = check_gate("scale_to_zero", approver="Priya Nair",
                            role="platform_lead", approved_action="scale_to_zero")
    assert allowed
    routine, _ = check_gate("rollout")
    assert routine


def test_scenario_runs_end_to_end():
    lines = run_scenario()
    assert len(lines) == 7
    assert "versions=['v2']" in lines[3]
    assert "allowed=False" in lines[5]
