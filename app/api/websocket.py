"""WebSocket endpoints for real-time chat."""
from fastapi import WebSocket, WebSocketDisconnect
from fastapi.routing import APIRouter
import json
import logging
import base64
import asyncio

from app.core.agent import run_agent
from app.services.live_service import get_live_service
from app.utils.helpers import generate_session_id
from google.genai import types

logger = logging.getLogger(__name__)

router = APIRouter()


@router.websocket("/ws/ai-agent")
async def websocket_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for real-time AI agent interactions.
    
    Message format (Client → Server):
    {
        "type": "text",
        "content": "user message",
        "session_id": "optional session id"
    }
    
    Message format (Server → Client):
    {
        "type": "response",
        "content": "ai response",
        "tool_used": "search",
        "session_id": "session id"
    }
    """
    await websocket.accept()
    session_id = generate_session_id()
    
    try:
        # Send connection confirmation
        await websocket.send_json({
            "type": "connected",
            "session_id": session_id,
            "message": "Connected to AI Agent"
        })
        
        logger.info(f"WebSocket connection established: {session_id}")
        
        while True:
            # Receive message from client
            data = await websocket.receive_text()
            
            try:
                message = json.loads(data)
                message_type = message.get("type", "text")
                
                if message_type == "text":
                    query = message.get("content") or message.get("message", "")
                    current_session_id = message.get("session_id") or session_id
                    
                    if not query:
                        await websocket.send_json({
                            "type": "error",
                            "content": "Empty query received"
                        })
                        continue
                    
                    logger.info(f"WebSocket query: {query[:100]}...")
                    
                    # Process query with agent
                    result = await run_agent(query, current_session_id)
                    
                    # Send response
                    await websocket.send_json({
                        "type": "response",
                        "content": result["content"],
                        "tool_used": result["tool_used"],
                        "session_id": result["session_id"],
                        "metadata": result.get("metadata", {})
                    })
                    
                elif message_type == "audio":
                    # Audio handling (for future implementation)
                    await websocket.send_json({
                        "type": "error",
                        "content": "Audio processing not yet implemented"
                    })
                else:
                    await websocket.send_json({
                        "type": "error",
                        "content": f"Unknown message type: {message_type}"
                    })
                    
            except json.JSONDecodeError:
                await websocket.send_json({
                    "type": "error",
                    "content": "Invalid JSON format"
                })
            except Exception as e:
                logger.error(f"Error processing WebSocket message: {str(e)}", exc_info=True)
                await websocket.send_json({
                    "type": "error",
                    "content": f"Error processing message: {str(e)}"
                })
                
    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {session_id}")
    except Exception as e:
        logger.error(f"WebSocket error: {str(e)}", exc_info=True)
        try:
            await websocket.send_json({
                "type": "error",
                "content": f"Connection error: {str(e)}"
            })
        except:
            pass


@router.websocket("/ws/live-chat")
async def live_chat_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for Live API chat with real-time audio support.
    
    This endpoint bridges between the client WebSocket and Gemini's Live API WebSocket,
    enabling real-time bidirectional audio and text streaming.
    
    Message format (Client → Server):
    {
        "type": "text" | "audio" | "setup",
        "content": "text message" (for text)
        "audio": "base64 encoded audio data" (for audio)
        "mime_type": "audio/pcm" (for audio)
        "config": {...} (for setup)
    }
    
    Message format (Server → Client):
    {
        "type": "text" | "audio" | "connected" | "error" | "turn_complete",
        "content": "response text" (for text)
        "audio": "base64 encoded audio" (for audio)
        "mime_type": "audio/..." (for audio)
    }
    """
    await websocket.accept()
    session_id = generate_session_id()
    live_service = None
    live_session = None
    
    try:
        # Send connection confirmation
        await websocket.send_json({
            "type": "connected",
            "session_id": session_id,
            "message": "Connected to Live API",
            "features": ["audio", "text"]
        })
        
        logger.info(f"Live API WebSocket connection established: {session_id}")
        
        # Initialize Live API service
        live_service = get_live_service()
        
        # Use async context manager for Live API session
        async with live_service.create_session() as live_session:
            logger.info(f"Live API session created for {session_id}")
            
            # Flag to control the receive loop
            receiving = True
            
            async def receive_from_client():
                """Receive messages from client and send to Live API."""
                nonlocal receiving
                try:
                    while receiving:
                        # Receive message from client
                        data = await websocket.receive_text()
                        
                        try:
                            message = json.loads(data)
                            message_type = message.get("type", "text")
                            
                            if message_type == "text":
                                # Send text to Live API
                                text_content = message.get("content", "")
                                if text_content:
                                    logger.info(f"Sending text to Live API: {text_content[:50]}...")
                                    await live_session.send_client_content(
                                        turns=[types.Content(
                                            parts=[types.Part(text=text_content)]
                                        )],
                                        turn_complete=True
                                    )
                            
                            elif message_type == "audio":
                                # Send audio to Live API
                                audio_b64 = message.get("audio", "")
                                mime_type = message.get("mime_type", "audio/pcm")
                                
                                if audio_b64:
                                    try:
                                        audio_data = base64.b64decode(audio_b64)
                                        logger.info(f"Sending audio to Live API: {len(audio_data)} bytes")
                                        await live_session.send_realtime_input(
                                            audio=types.Blob(
                                                mime_type=mime_type,
                                                data=audio_data
                                            )
                                        )
                                    except Exception as e:
                                        logger.error(f"Error decoding audio: {e}")
                                        await websocket.send_json({
                                            "type": "error",
                                            "content": f"Error processing audio: {str(e)}"
                                        })
                            
                            elif message_type == "audio_stream_end":
                                # Signal end of audio stream to Live API
                                logger.info("Received audioStreamEnd from client, signaling to Live API")
                                try:
                                    await live_session.send_realtime_input(
                                        audio_stream_end=True
                                    )
                                    logger.info("Audio stream end signal sent to Gemini")
                                except Exception as e:
                                    logger.error(f"Error sending audio stream end: {e}")
                                    await websocket.send_json({
                                        "type": "error",
                                        "content": f"Error signaling stream end: {str(e)}"
                                    })
                            
                            elif message_type == "tool_response":
                                # Handle tool responses if using tools
                                tool_response = message.get("response")
                                if tool_response:
                                    await live_session.send_tool_response(
                                        function_responses=[types.FunctionResponse(
                                            id=tool_response.get("id"),
                                            name=tool_response.get("name"),
                                            response=tool_response.get("response")
                                        )]
                                    )
                            
                            else:
                                await websocket.send_json({
                                    "type": "error",
                                    "content": f"Unknown message type: {message_type}"
                                })
                                
                        except json.JSONDecodeError:
                            await websocket.send_json({
                                "type": "error",
                                "content": "Invalid JSON format"
                            })
                        except Exception as e:
                            logger.error(f"Error processing client message: {e}", exc_info=True)
                            await websocket.send_json({
                                "type": "error",
                                "content": f"Error: {str(e)}"
                            })
                except WebSocketDisconnect:
                    logger.info("Client disconnected")
                    receiving = False
                except Exception as e:
                    logger.error(f"Error in receive_from_client: {e}", exc_info=True)
                    receiving = False
            
            async def send_to_client():
                """Receive messages from Live API and send to client."""
                nonlocal receiving
                try:
                    async for live_message in live_session.receive():
                        if not receiving:
                            break
                        
                        # Handle setup complete
                        if hasattr(live_message, 'setup_complete') and live_message.setup_complete:
                            logger.info("Live API setup complete")
                            await websocket.send_json({
                                "type": "setup_complete",
                                "content": "Live API session ready"
                            })
                        
                        # Handle server content (text/audio responses)
                        if hasattr(live_message, 'server_content') and live_message.server_content:
                            server_content = live_message.server_content
                            
                            # Check for model turn (response)
                            if hasattr(server_content, 'model_turn') and server_content.model_turn:
                                for part in server_content.model_turn.parts:
                                    # Text response
                                    if hasattr(part, 'text') and part.text:
                                        logger.info(f"Sending text to client: {part.text[:50]}...")
                                        await websocket.send_json({
                                            "type": "text",
                                            "content": part.text
                                        })
                                    
                                    # Audio response
                                    if hasattr(part, 'inline_data') and part.inline_data:
                                        audio_data = part.inline_data.data
                                        mime_type = part.inline_data.mime_type
                                        audio_b64 = base64.b64encode(audio_data).decode('utf-8')
                                        logger.info(f"Sending audio to client: {len(audio_data)} bytes")
                                        await websocket.send_json({
                                            "type": "audio",
                                            "audio": audio_b64,
                                            "mime_type": mime_type
                                        })
                            
                            # Check if turn is complete
                            if hasattr(server_content, 'turn_complete') and server_content.turn_complete:
                                logger.info("Turn complete")
                                await websocket.send_json({
                                    "type": "turn_complete"
                                })
                        
                        # Handle tool calls
                        if hasattr(live_message, 'tool_call') and live_message.tool_call:
                            logger.info(f"Tool call received: {live_message.tool_call}")
                            await websocket.send_json({
                                "type": "tool_call",
                                "content": str(live_message.tool_call)
                            })
                        
                        # Handle tool call cancellation
                        if hasattr(live_message, 'tool_call_cancellation') and live_message.tool_call_cancellation:
                            logger.info("Tool call cancelled")
                            await websocket.send_json({
                                "type": "tool_call_cancelled"
                            })
                        
                except Exception as e:
                    logger.error(f"Error in send_to_client: {e}", exc_info=True)
                    receiving = False
                    try:
                        await websocket.send_json({
                            "type": "error",
                            "content": f"Live API error: {str(e)}"
                        })
                    except:
                        pass
            
            # Run both tasks concurrently
            await asyncio.gather(
                receive_from_client(),
                send_to_client(),
                return_exceptions=True
            )
        
    except WebSocketDisconnect:
        logger.info(f"Live API WebSocket disconnected: {session_id}")
    except Exception as e:
        logger.error(f"Live API WebSocket error: {str(e)}", exc_info=True)
        try:
            await websocket.send_json({
                "type": "error",
                "content": f"Connection error: {str(e)}"
            })
        except:
            pass

