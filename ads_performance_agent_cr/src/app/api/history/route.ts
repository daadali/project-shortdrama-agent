import { NextRequest, NextResponse } from "next/server";

export async function GET(request: NextRequest) {
  const { searchParams } = new URL(request.url);
  const threadId = searchParams.get("thread_id");

  if (!threadId) {
    return NextResponse.json({ error: "Missing thread_id" }, { status: 400 });
  }

  const iapToken = request.headers.get("x-goog-iap-jwt-assertion");
  const localEmail = request.headers.get("x-local-user-email");
  const cookieEmail = request.cookies.get("local_user_email")?.value;
  const isAnonymous = !iapToken && !localEmail && !cookieEmail;

  if (isAnonymous) {
    console.log(`[api/history] Short-circuiting anonymous thread history fetch for thread_id=${threadId}`);
    return NextResponse.json({ events: [], state: {} });
  }

  const agentUrl = (process.env.AGENT_URL || "http://localhost:8000").replace(/\/$/, "");
  const targetUrl = `${agentUrl}/history?thread_id=${encodeURIComponent(threadId)}`;

  try {
    console.log(`Proxying history request to: ${targetUrl}`);
    const response = await fetch(targetUrl);
    
    if (!response.ok) {
      console.error(`Failed to fetch history from agent: ${response.statusText}`);
      return NextResponse.json({ error: "Failed to fetch history from agent" }, { status: response.status });
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    console.error("Error proxying history request:", error);
    return NextResponse.json({ error: "Internal Server Error" }, { status: 500 });
  }
}
