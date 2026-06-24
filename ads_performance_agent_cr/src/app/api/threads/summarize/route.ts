import { NextRequest, NextResponse } from "next/server";

export async function POST(request: NextRequest) {
  const agentUrl = process.env.AGENT_URL || "http://localhost:8000";
  const targetUrl = `${agentUrl}/threads/summarize`;

  try {
    const body = await request.json();
    console.log(`Proxying summarize request to: ${targetUrl}`);
    const response = await fetch(targetUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    
    if (!response.ok) {
      console.error(`Failed to fetch summary from agent: ${response.statusText}`);
      return NextResponse.json({ error: "Failed to fetch summary from agent" }, { status: response.status });
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    console.error("Error proxying summarize request:", error);
    return NextResponse.json({ error: "Internal Server Error" }, { status: 500 });
  }
}
