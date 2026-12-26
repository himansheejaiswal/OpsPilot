
import os
from kubernetes import client
from kubernetes.client.exceptions import ApiException


class KubernetesMonitor:
    def __init__(self):
        self.api_url = os.getenv(
            "KUBERNETES_API_URL",
            "https://host.docker.internal:6443"
        )

        token_file = os.getenv("KUBERNETES_TOKEN_FILE")
        ca_file = os.getenv("KUBERNETES_CA_FILE")

        if not token_file or not ca_file:
            raise RuntimeError("Kubernetes credential paths are missing")

        with open(token_file, "r", encoding="utf-8") as file:
            token = file.read().strip()

        if not token:
            raise RuntimeError("Kubernetes token is empty")

        if not os.path.isfile(ca_file):
            raise RuntimeError("Kubernetes CA certificate not found")

        configuration = client.Configuration()
        configuration.host = self.api_url
        configuration.verify_ssl = True
        configuration.ssl_ca_cert = ca_file
        configuration.assert_hostname = "127.0.0.1"
        configuration.tls_server_name = "127.0.0.1"
        configuration.api_key["authorization"] = token
        configuration.api_key_prefix["authorization"] = "Bearer"

        self.api_client = client.ApiClient(configuration)
        self.core_api = client.CoreV1Api(self.api_client)
        self.apps_api = client.AppsV1Api(self.api_client)

    def get_status(self):
        try:
            result = self.core_api.list_namespace(_request_timeout=10)
            return {
                "connected": True,
                "server": self.api_url,
                "namespace_count": len(result.items)
            }
        except Exception as error:
            return {"connected": False, "error": str(error)}

    def get_nodes(self):
        try:
            result = self.core_api.list_node(_request_timeout=10)
            nodes = []

            for node in result.items:
                conditions = node.status.conditions or []
                ready = any(
                    condition.type == "Ready" and condition.status == "True"
                    for condition in conditions
                )

                nodes.append({
                    "name": node.metadata.name,
                    "status": "Ready" if ready else "NotReady",
                    "kubernetes_version": node.status.node_info.kubelet_version,
                    "os": node.status.node_info.os_image
                })

            return {"success": True, "count": len(nodes), "nodes": nodes}
        except Exception as error:
            return {"success": False, "error": str(error)}

    def get_pods(self):
        try:
            result = self.core_api.list_pod_for_all_namespaces(
                _request_timeout=10
            )
            pods = []

            for pod in result.items:
                containers = pod.status.container_statuses or []
                restart_count = sum(c.restart_count for c in containers)

                pods.append({
                    "name": pod.metadata.name,
                    "namespace": pod.metadata.namespace,
                    "status": pod.status.phase,
                    "node": pod.spec.node_name,
                    "restart_count": restart_count
                })

            return {"success": True, "count": len(pods), "pods": pods}
        except Exception as error:
            return {"success": False, "error": str(error)}

    def get_deployments(self):
        try:
            result = self.apps_api.list_deployment_for_all_namespaces(
                _request_timeout=10
            )
            deployments = []

            for deployment in result.items:
                deployments.append({
                    "name": deployment.metadata.name,
                    "namespace": deployment.metadata.namespace,
                    "desired_replicas": deployment.spec.replicas or 0,
                    "ready_replicas": deployment.status.ready_replicas or 0,
                    "available_replicas": (
                        deployment.status.available_replicas or 0
                    )
                })

            return {
                "success": True,
                "count": len(deployments),
                "deployments": deployments
            }
        except Exception as error:
            return {"success": False, "error": str(error)}

    def close(self):
        self.api_client.close()
