"""A tiny deterministic model of declarative reconciliation.

You declare desired state (N copies of version V). The reconciler
compares desired vs actual and acts: place missing pods, replace
crashed pods, reschedule pods off dead nodes, roll out a new version
a few pods at a time. Pods are replaceable; the Service name is stable.
Standard library only; no real cluster, network, or cloud.
"""
from dataclasses import dataclass, field


@dataclass
class Pod:
    name: str
    version: str
    node: str
    healthy: bool = True


@dataclass
class Cluster:
    nodes: list
    desired_replicas: int = 3
    desired_version: str = "v1"
    pods: list = field(default_factory=list)
    dead_nodes: set = field(default_factory=set)
    _counter: int = 0

    def _healthy_nodes(self):
        return [n for n in self.nodes if n not in self.dead_nodes]

    def _place(self, version):
        healthy = self._healthy_nodes()
        if not healthy:
            return None
        # Spread: pick the healthy node with the fewest pods.
        counts = {n: 0 for n in healthy}
        for pod in self.pods:
            if pod.node in counts:
                counts[pod.node] += 1
        node = min(healthy, key=lambda n: counts[n])
        self._counter += 1
        pod = Pod(name=f"checkout-{self._counter}", version=version, node=node)
        self.pods.append(pod)
        return pod

    def reconcile(self):
        """One pass of the loop: make actual match desired. Returns actions."""
        actions = []
        # Remove pods on dead nodes or crashed pods (they will be replaced).
        survivors = []
        for pod in self.pods:
            if pod.node in self.dead_nodes:
                actions.append(f"evicted {pod.name} from dead node {pod.node}")
            elif not pod.healthy:
                actions.append(f"restarted crashed {pod.name}")
            else:
                survivors.append(pod)
        self.pods = survivors
        # Scale up to desired count with the desired version.
        while len(self.pods) < self.desired_replicas:
            pod = self._place(self.desired_version)
            if pod is None:
                actions.append("pending: no healthy node available")
                break
            actions.append(f"placed {pod.name} ({pod.version}) on {pod.node}")
        # Scale down if we have too many (remove newest first).
        while len(self.pods) > self.desired_replicas:
            pod = self.pods.pop()
            actions.append(f"removed extra {pod.name}")
        return actions

    def crash_pod(self, name):
        for pod in self.pods:
            if pod.name == name:
                pod.healthy = False
                return True
        return False

    def kill_node(self, node):
        self.dead_nodes.add(node)

    def rollout(self, new_version, max_unavailable=1):
        """Gradual rollout: replace old pods a few at a time.

        Each step removes up to max_unavailable old pods, reconciles
        replacements in the new version, and keeps the healthy count
        at or above desired - max_unavailable throughout.
        """
        self.desired_version = new_version
        steps = []
        while any(p.version != new_version for p in self.pods):
            old = [p for p in self.pods if p.version != new_version]
            for pod in old[:max_unavailable]:
                self.pods.remove(pod)
                steps.append(f"terminated {pod.name} ({pod.version})")
            steps.extend(self.reconcile())
        return steps

    def service_endpoints(self):
        """The stable Service routes only to healthy pods."""
        return [p.name for p in self.pods if p.healthy and p.node not in self.dead_nodes]

    def actual(self):
        return {"replicas": len(self.pods),
                "versions": sorted({p.version for p in self.pods}),
                "nodes_used": sorted({p.node for p in self.pods})}
