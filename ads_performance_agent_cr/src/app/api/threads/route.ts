import { NextRequest, NextResponse } from "next/server";

export async function GET(request: NextRequest) {
  const { searchParams } = new URL(request.url);
  const userId = searchParams.get("user_id");

  if (!userId) {
    return NextResponse.json({ error: "Missing user_id" }, { status: 400 });
  }

  const agentUrl = (process.env.AGENT_URL || "http://localhost:8000").replace(/\/$/, "");
  const targetUrl = `${agentUrl}/custom/threads?user_id=${encodeURIComponent(userId)}`;

  try {
    console.log(`Proxying threads request to: ${targetUrl}`);
    const response = await fetch(targetUrl);
    
    if (!response.ok) {
      console.error(`Failed to fetch threads from agent: ${response.statusText}`);
      return NextResponse.json({ error: "Failed to fetch threads from agent" }, { status: response.status });
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    console.error("Error proxying threads request:", error);
    return NextResponse.json({ error: "Internal Server Error" }, { status: 500 });
  }
}

export async function DELETE(request: NextRequest) {
  const { searchParams } = new URL(request.url);
  const threadId = searchParams.get("thread_id");

  if (!threadId) {
    return NextResponse.json({ error: "Missing thread_id" }, { status: 400 });
  }

  const agentUrl = (process.env.AGENT_URL || "http://localhost:8000").replace(/\/$/, "");
  const targetUrl = `${agentUrl}/custom/threads?thread_id=${encodeURIComponent(threadId)}`;

  try {
    console.log(`Proxying thread deletion to: ${targetUrl}`);
    const response = await fetch(targetUrl, {
      method: "DELETE",
    });
    
    if (!response.ok) {
      console.error(`Failed to delete thread from agent: ${response.statusText}`);
      return NextResponse.json({ error: "Failed to delete thread from agent" }, { status: response.status });
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    console.error("Error proxying thread deletion:", error);
    return NextResponse.json({ error: "Internal Server Error" }, { status: 500 });
  }
}

export async function POST(request: NextRequest) {
  const agentUrl = (process.env.AGENT_URL || "http://localhost:8000").replace(/\/$/, "");
  const targetUrl = `${agentUrl}/threads/title`;

  try {
    const body = await request.json();
    console.log(`Proxying save title request to: ${targetUrl}`);
    const response = await fetch(targetUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    
    if (!response.ok) {
      console.error(`Failed to save title: ${response.statusText}`);
      return NextResponse.json({ error: "Failed to save title" }, { status: response.status });
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    console.error("Error proxying save title request:", error);
    return NextResponse.json({ error: "Internal Server Error" }, { status: 500 });
  }
}
