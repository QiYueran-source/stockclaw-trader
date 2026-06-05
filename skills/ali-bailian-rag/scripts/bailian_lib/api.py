#!/opt/hermes/.venv/bin/python3

"""
阿里云百炼知识库 API 封装。

函数签名与官方文档保持一致：
https://help.aliyun.com/zh/model-studio/rag-knowledge-base-api-guide
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.request
from pathlib import Path

import requests
from alibabacloud_bailian20231229 import models as bailian_20231229_models
from alibabacloud_bailian20231229.client import Client as bailian20231229Client
from alibabacloud_tea_openapi import models as open_api_models
from alibabacloud_tea_util import models as util_models

from .config import CATEGORY_ID, PARSER, POLL_INTERVAL_SEC, SOURCE_TYPE


def _debug_report(hypothesis_id: str, location: str, msg: str, data: dict | None = None) -> None:
    # #region debug-point sync-upload-hang
    env_path = Path(".dbg/sync-upload-hang.env")
    url = "http://127.0.0.1:7777/event"
    session_id = "sync-upload-hang"
    try:
        content = env_path.read_text(encoding="utf-8")
        for line in content.splitlines():
            if line.startswith("DEBUG_SERVER_URL="):
                url = line.split("=", 1)[1].strip()
            elif line.startswith("DEBUG_SESSION_ID="):
                session_id = line.split("=", 1)[1].strip()
    except OSError:
        return
    payload = {
        "sessionId": session_id,
        "runId": "pre-fix",
        "hypothesisId": hypothesis_id,
        "location": location,
        "msg": f"[DEBUG] {msg}",
        "data": data or {},
        "ts": int(time.time() * 1000),
    }
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(req, timeout=2).read()
    except Exception:
        pass
    # #endregion


def _raise_if_api_failed(response, action: str) -> None:
    body = response.body
    if body is None:
        raise RuntimeError(f"{action} 失败: 空响应")
    if getattr(body, "success", True) is False or getattr(body, "data", None) is None:
        code = getattr(body, "code", "") or ""
        message = getattr(body, "message", "") or ""
        status = getattr(body, "status", "") or ""
        raise RuntimeError(f"{action} 失败 [{status} {code}]: {message}".strip())


def check_environment_variables() -> bool:
    required_vars = {
        "ALIBABA_CLOUD_ACCESS_KEY_ID": "阿里云访问密钥ID",
        "ALIBABA_CLOUD_ACCESS_KEY_SECRET": "阿里云访问密钥密码",
        "WORKSPACE_ID": "阿里云百炼业务空间ID",
        "BAILIAN_INDEX_ID": "目标知识库 ID",
    }
    missing = []
    for var, desc in required_vars.items():
        if not os.environ.get(var):
            missing.append(var)
            print(f"错误：请设置 {var} 环境变量 ({desc})")
    return not missing


def calculate_md5(file_path: str | Path) -> str:
    md5_hash = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            md5_hash.update(chunk)
    return md5_hash.hexdigest()


def get_file_size(file_path: str | Path) -> int:
    return os.path.getsize(file_path)


def create_client() -> bailian20231229Client:
    config = open_api_models.Config(
        access_key_id=os.environ.get("ALIBABA_CLOUD_ACCESS_KEY_ID"),
        access_key_secret=os.environ.get("ALIBABA_CLOUD_ACCESS_KEY_SECRET"),
    )
    config.endpoint = "bailian.cn-beijing.aliyuncs.com"
    return bailian20231229Client(config)


def apply_lease(client, category_id, file_name, file_md5, file_size, workspace_id):
    headers = {}
    request = bailian_20231229_models.ApplyFileUploadLeaseRequest(
        file_name=file_name,
        md_5=file_md5,
        size_in_bytes=file_size,
    )
    runtime = util_models.RuntimeOptions()
    return client.apply_file_upload_lease_with_options(
        category_id, workspace_id, request, headers, runtime,
    )


def _normalize_upload_headers(headers) -> dict[str, str]:
    if isinstance(headers, dict):
        return headers
    try:
        data = json.loads(json.dumps(headers, default=lambda o: getattr(o, "__dict__", str(o))))
        if isinstance(data, dict):
            return data
    except (TypeError, ValueError):
        pass
    raise RuntimeError("无法解析上传租约 headers")


def upload_file(pre_signed_url, headers, file_path):
    _debug_report("B", "api.py:upload_file:start", "start upload_file", {"file_path": str(file_path), "url_prefix": pre_signed_url[:80]})
    upload_headers = _normalize_upload_headers(headers)
    with open(file_path, "rb") as f:
        file_content = f.read()
    response = requests.put(
        pre_signed_url,
        data=file_content,
        headers={
            "X-bailian-extra": upload_headers["X-bailian-extra"],
            "Content-Type": upload_headers["Content-Type"],
        },
        timeout=120,
    )
    _debug_report("B", "api.py:upload_file:end", "finish upload_file", {"status_code": response.status_code})
    response.raise_for_status()


def add_file(client: bailian20231229Client, lease_id: str, parser: str, category_id: str, workspace_id: str):
    headers = {}
    request = bailian_20231229_models.AddFileRequest(
        lease_id=lease_id,
        parser=parser,
        category_id=category_id,
    )
    runtime = util_models.RuntimeOptions()
    return client.add_file_with_options(workspace_id, request, headers, runtime)


def describe_file(client, workspace_id, file_id):
    headers = {}
    request = bailian_20231229_models.DescribeFileRequest()
    runtime = util_models.RuntimeOptions()
    return client.describe_file_with_options(workspace_id, file_id, request, headers, runtime)


def submit_index_add_documents_job(client, workspace_id, index_id, file_id, source_type):
    headers = {}
    request = bailian_20231229_models.SubmitIndexAddDocumentsJobRequest(
        index_id=index_id,
        document_ids=[file_id],
        source_type=source_type,
    )
    runtime = util_models.RuntimeOptions()
    return client.submit_index_add_documents_job_with_options(
        workspace_id, request, headers, runtime,
    )


def get_index_job_status(client, workspace_id, job_id, index_id):
    headers = {}
    request = bailian_20231229_models.GetIndexJobStatusRequest(
        index_id=index_id,
        job_id=job_id,
    )
    runtime = util_models.RuntimeOptions()
    return client.get_index_job_status_with_options(workspace_id, request, headers, runtime)


def delete_index_document(client, workspace_id, index_id, file_id):
    headers = {}
    request = bailian_20231229_models.DeleteIndexDocumentRequest(
        index_id=index_id,
        document_ids=[file_id],
    )
    runtime = util_models.RuntimeOptions()
    return client.delete_index_document_with_options(workspace_id, request, headers, runtime)


def delete_file(client, workspace_id, file_id):
    """删除数据连接层文件（DeleteFile API）。"""
    headers = {}
    request = bailian_20231229_models.DeleteFileRequest()
    runtime = util_models.RuntimeOptions()
    return client.delete_file_with_options(file_id, workspace_id, request, headers, runtime)


def wait_file_parsed(client, workspace_id, file_id) -> None:
    while True:
        response = describe_file(client, workspace_id, file_id)
        status = response.body.data.status
        _debug_report("C", "api.py:wait_file_parsed", "poll file parse status", {"file_id": file_id, "status": status})
        if status == "PARSE_SUCCESS":
            return
        if status in ("INIT", "PARSING"):
            time.sleep(POLL_INTERVAL_SEC)
            continue
        raise RuntimeError(f"文件解析失败，状态: {status}")


def wait_index_job(client, workspace_id, job_id, index_id) -> None:
    while True:
        response = get_index_job_status(client, workspace_id, job_id, index_id)
        status = response.body.data.status
        _debug_report("D", "api.py:wait_index_job", "poll index job status", {"job_id": job_id, "index_id": index_id, "status": status})
        if status == "COMPLETED":
            return
        if status in ("PENDING", "RUNNING"):
            time.sleep(POLL_INTERVAL_SEC)
            continue
        raise RuntimeError(f"知识库导入失败，任务状态: {status}")


def upload_and_import_to_index(
    client: bailian20231229Client,
    file_path: str | Path,
    cloud_name: str,
    workspace_id: str,
    index_id: str,
    category_id: str = CATEGORY_ID,
    parser: str = PARSER,
    source_type: str = SOURCE_TYPE,
) -> str:
    """
    上传文件到数据连接层并追加导入知识库，返回新 file_id。

    流程与官方 update_knowledge_base 步骤 3-8 一致。
    """
    file_md5 = calculate_md5(file_path)
    file_size = get_file_size(file_path)

    _debug_report("A", "api.py:upload_and_import_to_index:lease", "apply lease start", {"cloud_name": cloud_name, "file_size": file_size})
    lease_response = apply_lease(client, category_id, cloud_name, file_md5, file_size, workspace_id)
    _raise_if_api_failed(lease_response, "申请上传租约")
    lease_id = lease_response.body.data.file_upload_lease_id
    upload_url = lease_response.body.data.param.url
    upload_headers = lease_response.body.data.param.headers
    _debug_report("A", "api.py:upload_and_import_to_index:lease", "apply lease success", {"lease_id": lease_id})

    upload_file(upload_url, upload_headers, file_path)

    _debug_report("B", "api.py:upload_and_import_to_index:add_file", "add_file start", {"lease_id": lease_id})
    add_response = add_file(client, lease_id, parser, category_id, workspace_id)
    _raise_if_api_failed(add_response, "导入数据连接层")
    file_id = add_response.body.data.file_id
    _debug_report("B", "api.py:upload_and_import_to_index:add_file", "add_file success", {"file_id": file_id})

    wait_file_parsed(client, workspace_id, file_id)

    _debug_report("D", "api.py:upload_and_import_to_index:index_job", "submit index job start", {"file_id": file_id, "index_id": index_id})
    index_add_response = submit_index_add_documents_job(
        client, workspace_id, index_id, file_id, source_type,
    )
    _raise_if_api_failed(index_add_response, "提交知识库导入任务")
    job_id = index_add_response.body.data.id
    _debug_report("D", "api.py:upload_and_import_to_index:index_job", "submit index job success", {"job_id": job_id})
    wait_index_job(client, workspace_id, job_id, index_id)

    return file_id


def list_index_documents_page(
    client, workspace_id, index_id, page_number=1, page_size=50,
):
    headers = {}
    request = bailian_20231229_models.ListIndexDocumentsRequest(
        index_id=index_id,
        page_number=page_number,
        page_size=page_size,
    )
    runtime = util_models.RuntimeOptions()
    return client.list_index_documents_with_options(
        workspace_id, request, headers, runtime,
    )


def list_all_index_documents(client, workspace_id, index_id) -> list:
    documents = []
    page_number = 1
    page_size = 50
    while True:
        response = list_index_documents_page(
            client, workspace_id, index_id, page_number, page_size,
        )
        _raise_if_api_failed(response, "查询知识库文档列表")
        data = response.body.data
        batch = data.documents or []
        documents.extend(batch)
        total = data.total_count or 0
        if not batch or page_number * page_size >= total:
            break
        page_number += 1
    return documents


def list_datacenter_files_page(
    client, workspace_id, category_id=CATEGORY_ID, next_token=None, max_results=50,
):
    headers = {}
    request = bailian_20231229_models.ListFileRequest(
        category_id=category_id,
        max_results=max_results,
        next_token=next_token,
    )
    runtime = util_models.RuntimeOptions()
    return client.list_file_with_options(workspace_id, request, headers, runtime)


def list_all_datacenter_files(client, workspace_id, category_id=CATEGORY_ID) -> list:
    files = []
    next_token = None
    while True:
        response = list_datacenter_files_page(
            client, workspace_id, category_id, next_token=next_token,
        )
        _raise_if_api_failed(response, "查询数据连接层文件列表")
        data = response.body.data
        batch = data.file_list or []
        files.extend(batch)
        next_token = data.next_token
        if not next_token or not batch:
            break
    return files


def retrieve_index(
    client, workspace_id, index_id, query, top_k=5,
):
    headers = {}
    top_k = max(1, min(top_k, 20))
    request = bailian_20231229_models.RetrieveRequest(
        index_id=index_id,
        query=query,
        dense_similarity_top_k=top_k,
        rerank_top_n=top_k,
    )
    runtime = util_models.RuntimeOptions()
    return client.retrieve_with_options(workspace_id, request, headers, runtime)
