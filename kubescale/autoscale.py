"""Autoscaling decisions from signals, with guardrails.

Signals: CPU per pod, requests per second, queue depth, and a known
schedule (for example a lunch peak). Guardrails: minimum and maximum
copies, a cooldown so the count does not flap, and a hard rule that
idle is not crashed - a quiet service scales down to its minimum,
it is never restarted or scaled to zero by the autoscaler.
"""


class Autoscaler:
    def __init__(self, min_replicas=2, max_replicas=12, cpu_target=70,
                 rps_per_pod=100, queue_per_pod=50, cooldown_ticks=2):
        self.min_replicas = min_replicas
        self.max_replicas = max_replicas
        self.cpu_target = cpu_target
        self.rps_per_pod = rps_per_pod
        self.queue_per_pod = queue_per_pod
        self.cooldown_ticks = cooldown_ticks
        self._last_change_tick = -10 ** 9
        self._last_direction = None

    def _wanted(self, current, cpu_percent, rps, queue_depth, scheduled_min):
        wanted = self.min_replicas
        if cpu_percent > 0:
            # Copies needed so per-pod CPU lands near the target.
            import math
            wanted = max(wanted, math.ceil(current * cpu_percent / self.cpu_target))
        if rps > 0:
            import math
            wanted = max(wanted, math.ceil(rps / self.rps_per_pod))
        if queue_depth > 0:
            import math
            wanted = max(wanted, math.ceil(queue_depth / self.queue_per_pod))
        wanted = max(wanted, scheduled_min)
        return max(self.min_replicas, min(self.max_replicas, wanted))

    def decide(self, current, tick, cpu_percent=0, rps=0, queue_depth=0,
               scheduled_min=0, crashed_pods=0):
        """Return (new_replicas, reason). Crash handling is separate:
        crashed pods are replaced by reconciliation, not by scaling."""
        if crashed_pods > 0 and cpu_percent == 0 and rps == 0 and queue_depth == 0:
            return current, "crashed pods are replaced, not scaled; count unchanged"
        wanted = self._wanted(current, cpu_percent, rps, queue_depth, scheduled_min)
        if wanted == current:
            return current, "signals within target; no change"
        direction = "up" if wanted > current else "down"
        # Cooldown: do not reverse direction immediately (anti-flapping).
        if (self._last_direction and direction != self._last_direction
                and tick - self._last_change_tick < self.cooldown_ticks):
            return current, "cooldown: holding to avoid flapping"
        self._last_change_tick = tick
        self._last_direction = direction
        if wanted >= self.max_replicas and direction == "up":
            return wanted, "scaled to maximum; shed low-priority work and alert"
        if direction == "down":
            return wanted, "quiet signals; scaled down toward minimum (idle is healthy)"
        return wanted, "busy signals; scaled up"
