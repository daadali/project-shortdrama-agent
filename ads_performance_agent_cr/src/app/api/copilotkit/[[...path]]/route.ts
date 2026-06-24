import {
  CopilotRuntime,
  ExperimentalEmptyAdapter,
} from "@copilotkit/runtime";
import { createCopilotRuntimeHandler } from "@copilotkit/runtime/v2";
import { HttpAgent } from "@ag-ui/client";
import { NextRequest } from "next/server";
import * as fs from "fs";
import * as path from "path";

// Helper to write logs to a persistent debug file (disabled to prevent disk explosion)
const writeDebugLog = (msg: string) => {};

// 1. You can use any service adapter here for multi-agent support. We use
//    the empty adapter since we're only using one agent.
const serviceAdapter = new ExperimentalEmptyAdapter();

// 3. Build a Next.js API route that handles the CopilotKit runtime requests.
const handleRequestWrapper = async (req: NextRequest) => {
  const pathname = req.nextUrl.pathname;
  writeDebugLog(`Received request at ${pathname}`);
  
  // Extract IAP token or local user email to identify user
  const iapToken = req.headers.get("x-goog-iap-jwt-assertion");
  const localEmail = req.headers.get("x-local-user-email");
  const cookieEmail = req.cookies.get("local_user_email")?.value;
  const userIdentifier = iapToken || localEmail || cookieEmail || "anonymous";
  
  writeDebugLog(`User Identifier for history: ${userIdentifier}`);

  const agentBaseUrl = process.env.AGENT_URL || "http://localhost:8000/";

  // Extract threadId: Prioritize HTTP headers (the absolute source of truth!)
  let reqThreadId: string | undefined = 
    req.headers.get("x-copilotkit-thread-id") || 
    req.headers.get("copilotkit-thread-id") || 
    req.nextUrl.searchParams.get("threadId") ||
    req.nextUrl.searchParams.get("thread_id") ||
    undefined;

  writeDebugLog(`Method: ${req.method}, Pathname: ${pathname}`);
  writeDebugLog(`Headers Resolved reqThreadId: ${reqThreadId}`);

  // Only fallback to parsed JSON request body payload if not resolved from headers
  if (!reqThreadId && req.method === "POST") {
    try {
      const reqClone = req.clone();
      const body = await reqClone.json();
      writeDebugLog(`Request JSON body: ${JSON.stringify(body)}`);
      
      const findThreadId = (obj: any): string | undefined => {
        if (!obj || typeof obj !== 'object') return undefined;
        if (typeof obj.threadId === 'string') return obj.threadId;
        if (typeof obj.thread_id === 'string') return obj.thread_id;
        for (const key of Object.keys(obj)) {
          const found = findThreadId(obj[key]);
          if (found) return found;
        }
        return undefined;
      };
      reqThreadId = findThreadId(body);
      if (reqThreadId) {
        writeDebugLog(`Extracted threadId from fallback payload body: ${reqThreadId}`);
      }
    } catch (e: any) {
      writeDebugLog(`Failed to parse request body for threadId: ${e.message}`);
    }
  }

  writeDebugLog(`Final Resolved reqThreadId: ${reqThreadId}`);

  // Create the CopilotRuntime instance per request to inject user ID or context
  const runtime = new CopilotRuntime({
    remoteActions: [
      { url: agentBaseUrl },
    ],
    agents: {
      // Our FastAPI endpoint URL
      my_agent: new HttpAgent({
        url: agentBaseUrl,
        threadId: reqThreadId,
      }),
    },
  });

  if (serviceAdapter) {
    runtime.handleServiceAdapter(serviceAdapter);
  }
  
  try {
    // Standard single-route handler for GQL POST requests to base path
    const singleRouteHandler = createCopilotRuntimeHandler({
      runtime: runtime.instance,
      basePath: "/api/copilotkit",
      mode: "single-route",
      cors: true,
    });

    // RESTful multi-route handler for sub-paths like /info and /threads
    const multiRouteHandler = createCopilotRuntimeHandler({
      runtime: runtime.instance,
      basePath: "/api/copilotkit",
      mode: "multi-route",
      cors: true,
    });

    // Route to singleRouteHandler if requesting the exact base path (with or without trailing slash)
    const isBasePath = pathname === "/api/copilotkit" || pathname === "/api/copilotkit/";
    const handler = isBasePath ? singleRouteHandler : multiRouteHandler;

    const response = await handler(req);
    console.log(`Response from handler status for ${pathname}:`, response.status);
    return response;
  } catch (error) {
    console.error("Error in /api/copilotkit:", error);
    const errorStr = String(error);
    if (errorStr.includes("503") || errorStr.includes("high demand") || errorStr.includes("UNAVAILABLE")) {
      return new Response(
        JSON.stringify({ 
          error: "Service Unavailable", 
          message: "The AI model is currently experiencing high demand. Please try again in a few minutes." 
        }), 
        { status: 503, headers: { "Content-Type": "application/json" } }
      );
    }
    return new Response(
      JSON.stringify({ error: "Internal Server Error", details: errorStr }), 
      { status: 500, headers: { "Content-Type": "application/json" } }
    );
  }
};

export const POST = handleRequestWrapper;
export const GET = handleRequestWrapper;
export const OPTIONS = handleRequestWrapper;
