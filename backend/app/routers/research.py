from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse, Response
from ..schemas.research import ResearchRequest, ResearchReport
from ..services.research_manager import ResearchManager, REPORTS_CACHE, SESSION_HISTORY
from ..integrations.openrouter_service import OpenRouterService

router = APIRouter(prefix="/research", tags=["research"])

@router.post("/run")
async def run_research(request: ResearchRequest, manager: ResearchManager = Depends()):
    """Trigger the company research process and return an SSE stream."""
    return StreamingResponse(
        manager.perform_research(request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # Disable buffering in reverse proxies like Nginx
        }
    )

@router.get("/history")
def get_history():
    """Retrieve session search history."""
    return SESSION_HISTORY

@router.get("/report/{domain}", response_model=ResearchReport)
def get_cached_report(domain: str):
    """Retrieve details for a completed research report in the current session cache."""
    if domain not in REPORTS_CACHE:
        raise HTTPException(status_code=404, detail="Report not found in cache. Run the research first.")
    return REPORTS_CACHE[domain]["report"]

@router.get("/download/{domain}")
def download_pdf(domain: str):
    """Download the generated report PDF file for a given company domain."""
    if domain not in REPORTS_CACHE:
        raise HTTPException(status_code=404, detail="PDF report not found in cache.")
    
    cache_item = REPORTS_CACHE[domain]
    pdf_bytes = cache_item.get("pdf")
    
    if not pdf_bytes:
        raise HTTPException(status_code=404, detail="PDF was not generated successfully for this report.")
        
    company_name = cache_item["report"].company_info.name
    filename = f"{company_name.lower().replace(' ', '_')}_research_report.pdf"
    
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename={filename}",
            "Access-Control-Expose-Headers": "Content-Disposition"
        }
    )

@router.get("/models")
async def get_models(openrouter: OpenRouterService = Depends()):
    """Fetch popular OpenRouter models available for research generation."""
    return await openrouter.get_available_models()
