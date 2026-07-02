from fastapi import APIRouter, HTTPException
from app.models.schemas import AgentTemplate, AgentListResponse

router = APIRouter()

BUILTIN_TEMPLATES = [
    AgentTemplate(id="job-application", name="Apply for a Job", description="Fill out and submit a job application form automatically", category="HR & Recruiting"),
    AgentTemplate(id="invoice-download", name="Invoice Downloading", description="Log in to a vendor portal and download invoices", category="Finance"),
    AgentTemplate(id="edd-de1", name="California EDD — DE1 Filing", description="Fill out the CA EDD DE1 form", category="Government"),
    AgentTemplate(id="irs-ss4", name="IRS — SS-4 Filing", description="File IRS Form SS-4 (EIN application)", category="Government"),
]

@router.get("/", response_model=AgentListResponse)
async def list_agents():
    return AgentListResponse(agents=BUILTIN_TEMPLATES)

@router.get("/{agent_id}", response_model=AgentTemplate)
async def get_agent(agent_id: str):
    for agent in BUILTIN_TEMPLATES:
        if agent.id == agent_id:
            return agent
    raise HTTPException(status_code=404, detail="Agent not found")