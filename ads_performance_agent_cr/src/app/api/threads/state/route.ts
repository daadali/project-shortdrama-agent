import { NextRequest, NextResponse } from "next/server";

export async function POST(request: NextRequest) {
  const agentUrl = (process.env.AGENT_URL || "http://localhost:8000").replace(/\/$/, "");
  const targetUrl = `${agentUrl}/threads/state`;

  try {
    const body = await request.json();
    console.log(`Proxying save state request to: ${targetUrl}`);
    const response = await fetch(targetUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    
    if (!response.ok) {
      console.error(`Failed to save state: ${response.statusText}`);
      return NextResponse.json({ error: "Failed to save state" }, { status: response.status });
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    console.error("Error proxying save state request:", error);
    return NextResponse.json({ error: "Internal Server Error" }, { status: 500 });
  }
}
