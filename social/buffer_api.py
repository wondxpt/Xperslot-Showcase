#!/usr/bin/env python3
"""Small, dependency-free Buffer GraphQL client for the personal LinkedIn workflow."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

API_URL = "https://api.buffer.com"


class BufferAPIError(RuntimeError):
    pass


def graphql(query: str) -> dict[str, Any]:
    token = os.environ.get("BUFFER_API_KEY", "").strip()
    if not token:
        raise BufferAPIError("Missing GitHub Actions secret BUFFER_API_KEY. Add a personal Buffer API key; never put it in a repository file.")
    payload = json.dumps({"query": query}).encode("utf-8")
    request = urllib.request.Request(
        API_URL,
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "xperslot-linkedin-publisher/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        # Never include request headers or credentials in logs.
        detail = exc.read(1200).decode("utf-8", "replace")
        raise BufferAPIError(f"Buffer API returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise BufferAPIError(f"Could not reach Buffer API: {exc.reason}") from exc
    if not isinstance(result, dict):
        raise BufferAPIError("Buffer API returned an unexpected response.")
    if result.get("errors"):
        messages = [str(item.get("message", "GraphQL error")) for item in result["errors"]]
        raise BufferAPIError("Buffer GraphQL error: " + "; ".join(messages))
    return result.get("data") or {}


def discover_linkedin_channel() -> tuple[str, dict[str, Any]]:
    organizations = graphql("""
      query {
        account {
          organizations { id name }
        }
      }
    """).get("account", {}).get("organizations", [])
    if not organizations:
        raise BufferAPIError("No Buffer organization was returned. Complete Buffer account setup first.")

    requested_channel = os.environ.get("BUFFER_LINKEDIN_CHANNEL_ID", "").strip()
    candidates: list[tuple[str, dict[str, Any]]] = []
    for organization in organizations:
        organization_id = organization["id"]
        channels = graphql(f"""
          query {{
            channels(input: {{ organizationId: {json.dumps(organization_id)} }}) {{
              id
              name
              service
            }}
          }}
        """).get("channels", [])
        for channel in channels:
            service = str(channel.get("service", "")).lower()
            if "linkedin" in service:
                candidates.append((organization_id, channel))

    if requested_channel:
        selected = [(org, channel) for org, channel in candidates if channel.get("id") == requested_channel]
        if len(selected) != 1:
            raise BufferAPIError("BUFFER_LINKEDIN_CHANNEL_ID does not match a LinkedIn channel in the connected Buffer account.")
        return selected[0]

    if len(candidates) != 1:
        names = [f"{channel.get('name')} ({channel.get('id')})" for _, channel in candidates]
        if not candidates:
            raise BufferAPIError("No LinkedIn profile is connected in Buffer. Connect your personal LinkedIn profile in Buffer first.")
        raise BufferAPIError("More than one LinkedIn channel exists. Add the desired channel ID as repository variable BUFFER_LINKEDIN_CHANNEL_ID. Matches: " + ", ".join(names))
    return candidates[0]


def fetch_channel_posts(organization_id: str, channel_id: str, statuses: list[str] | None = None) -> list[dict[str, Any]]:
    status_filter = ""
    if statuses:
        status_filter = ", status: [" + ", ".join(statuses) + "]"
    data = graphql(f"""
      query {{
        posts(
          first: 100
          input: {{
            organizationId: {json.dumps(organization_id)}
            filter: {{ channelIds: [{json.dumps(channel_id)}]{status_filter} }}
          }}
        ) {{
          edges {{
            node {{
              id
              text
              dueAt
              status
              channelId
              assets {{ id mimeType }}
            }}
          }}
          pageInfo {{ hasNextPage endCursor }}
        }}
      }}
    """)
    result = data.get("posts", {})
    posts = [edge.get("node", {}) for edge in result.get("edges", [])]
    if result.get("pageInfo", {}).get("hasNextPage"):
        print("[WARN] Buffer has more than 100 matching posts; the first page was used for duplicate checks.")
    return posts


def fetch_post(post_id: str) -> dict[str, Any]:
    data = graphql(f"""
      query {{
        post(input: {{ id: {json.dumps(post_id)} }}) {{
          id
          text
          dueAt
          status
          channelId
          assets {{ id mimeType }}
          metrics {{ type name value unit }}
          metricsUpdatedAt
        }}
      }}
    """)
    post = data.get("post")
    if not post:
        raise BufferAPIError(f"Buffer did not return the post {post_id} after creation.")
    return post


def create_scheduled_image_post(
    *,
    channel_id: str,
    text: str,
    due_at_utc: str,
    image_url: str,
) -> dict[str, Any]:
    query = f"""
      mutation {{
        createPost(input: {{
          text: {json.dumps(text)}
          channelId: {json.dumps(channel_id)}
          schedulingType: automatic
          mode: customScheduled
          dueAt: {json.dumps(due_at_utc)}
          assets: [{{ image: {{ url: {json.dumps(image_url)} }} }}]
        }}) {{
          ... on PostActionSuccess {{
            post {{
              id
              text
              dueAt
              status
              channelId
              assets {{ id mimeType }}
            }}
          }}
          ... on MutationError {{
            message
          }}
        }}
      }}
    """
    result = graphql(query).get("createPost", {})
    if result.get("message"):
        raise BufferAPIError("Buffer rejected the post: " + str(result["message"]))
    post = result.get("post")
    if not post or not post.get("id"):
        raise BufferAPIError("Buffer did not confirm the scheduled post.")
    return post


def aggregated_metrics(organization_id: str, channel_id: str, start_utc: str, end_utc: str) -> dict[str, Any]:
    data = graphql(f"""
      query {{
        aggregatedPostMetrics(input: {{
          organizationId: {json.dumps(organization_id)}
          startDateTime: {json.dumps(start_utc)}
          endDateTime: {json.dumps(end_utc)}
          channelIds: [{json.dumps(channel_id)}]
        }}) {{
          metrics {{ type name value unit }}
          metricsUpdatedAt
        }}
      }}
    """)
    return data.get("aggregatedPostMetrics") or {}
