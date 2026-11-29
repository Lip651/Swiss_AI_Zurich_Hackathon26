"""Messages: team channels, direct messages and AI-drafted escalations about a deal.

Direct messages and escalations also land in the recipients' inbox (the bell); team-channel messages
only raise the channel's unread count."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import llm
from app.api.deals import get_person, people_by_email
from app.api.deps import validate_model
from app.db import get_db
from app.deals import access, knowledge, messaging
from app.deals.domain import COUNTRY_NAMES
from app.deals.schemas import ChannelOut, DraftOut, DraftRequest, MessageCreate, MessageOut, MessagesRead
from app.models import Deal, DealMessage, DealPerson, MessageRead, Notification

router = APIRouter(prefix="/messages", tags=["messages"])

DRAFT_PROMPT = """You write short internal messages for a reinsurer's underwriting team (underwriters,
underwriting assistants, the CUO, pricing actuaries). Write 3-5 sentences, plain text, no subject line,
no greeting, no sign-off, first person as the sender. Always name the deal (cedent and deal name, #number),
where it stands and the relevant deadline, and end with one concrete ask. Use only the facts given;
never invent figures. Purpose "escalate": say why it needs the recipient's attention or decision now
(deadline at risk, blocked, needs authority) and what exactly you need. Purpose "question": ask for the
specific missing information."""


def _deal_title(deal: Deal | None) -> tuple[int | None, str | None]:
    return (deal.number, f"{deal.cedent} · {deal.name}") if deal else (None, None)


def to_out(db: Session, m: DealMessage, people: dict[str, DealPerson]) -> MessageOut:
    sender = people.get(m.sender)
    number, title = _deal_title(db.get(Deal, m.deal_id) if m.deal_id else None)
    return MessageOut(id=m.id, channel=m.channel, sender=m.sender, sender_name=sender.name if sender else m.sender,
                      sender_role=sender.role if sender else None, body=m.body, kind=m.kind,  # type: ignore[arg-type]
                      deal_id=m.deal_id, deal_number=number, deal_title=title, created_at=m.created_at)


def _channel_for(db: Session, person: DealPerson, channel: str, people: dict[str, DealPerson]) -> str:
    """The normalized channel, if the person is a member (404 otherwise: other people's DMs don't exist for you)."""
    try:
        channel = messaging.normalize(channel, people)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if person.email not in messaging.members(channel, people):
        raise HTTPException(status_code=404, detail="Channel not found")
    return channel


def _mark_read(db: Session, person: str, channel: str) -> None:
    row = db.get(MessageRead, (person, channel)) or MessageRead(person=person, channel=channel)
    row.read_at = datetime.now(timezone.utc)
    db.add(row)


@router.get("/channels", response_model=list[ChannelOut])
def list_channels(as_user: str = Query(...), db: Session = Depends(get_db)) -> list[ChannelOut]:
    """The viewer's team channels, then their direct conversations (most recent first)."""
    person = get_person(db, as_user)
    people = people_by_email(db)
    dms = [c for c in db.scalars(select(DealMessage.channel).where(DealMessage.channel.like("dm:%")).distinct())
           if person.email in c[3:].split("|")]
    reads = {r.channel: r.read_at for r in db.scalars(select(MessageRead).where(MessageRead.person == person.email))}
    out: list[ChannelOut] = []
    for cid in [*messaging.team_channels_of(person, people), *dms]:
        rows = db.execute(select(func.count(), func.max(DealMessage.created_at)).where(DealMessage.channel == cid)).one()
        unread_q = select(func.count()).where(DealMessage.channel == cid, DealMessage.sender != person.email)
        if cid in reads:
            unread_q = unread_q.where(DealMessage.created_at > reads[cid])
        last = db.scalar(select(DealMessage).where(DealMessage.channel == cid).order_by(DealMessage.created_at.desc()).limit(1))
        title, subtitle = messaging.title(cid, person.email, people)
        out.append(ChannelOut(id=cid, kind="dm" if cid.startswith("dm:") else "office" if cid.startswith("office:") else "team",
                              title=title, subtitle=subtitle, members=messaging.members(cid, people),
                              message_count=rows[0], unread=db.scalar(unread_q) or 0,
                              last_message=to_out(db, last, people) if last else None))
    teams = [c for c in out if c.kind != "dm"]
    direct = sorted((c for c in out if c.kind == "dm"), key=lambda c: c.last_message.created_at if c.last_message else datetime.min, reverse=True)
    return [*teams, *direct]


@router.get("", response_model=list[MessageOut])
def list_messages(as_user: str = Query(...), channel: str = Query(...), limit: int = Query(200, ge=1, le=1000),
                  db: Session = Depends(get_db)) -> list[MessageOut]:
    person = get_person(db, as_user)
    people = people_by_email(db)
    channel = _channel_for(db, person, channel, people)
    rows = db.scalars(select(DealMessage).where(DealMessage.channel == channel)
                      .order_by(DealMessage.created_at.desc()).limit(limit)).all()
    return [to_out(db, m, people) for m in reversed(rows)]


@router.post("/read", status_code=204)
def mark_read(body: MessagesRead, db: Session = Depends(get_db)) -> None:
    person = get_person(db, body.by)
    channel = _channel_for(db, person, body.channel, people_by_email(db))
    _mark_read(db, person.email, channel)
    db.commit()


@router.post("", response_model=MessageOut, status_code=201)
def send_message(body: MessageCreate, db: Session = Depends(get_db)) -> MessageOut:
    """Members write in a channel. A message about a deal needs every member to be allowed to see the deal;
    an escalation must be about a deal and is recorded in the deal's activity."""
    person = get_person(db, body.by)
    people = people_by_email(db)
    channel = _channel_for(db, person, body.channel, people)
    text = body.body.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Write a message first")
    deal = db.get(Deal, body.deal_id) if body.deal_id else None
    if body.deal_id and (deal is None or not access.can_see(person, deal)):
        raise HTTPException(status_code=404, detail="Deal not found")
    if body.kind == "escalation" and deal is None:
        raise HTTPException(status_code=400, detail="An escalation must be about a deal")
    recipients = [m for m in messaging.members(channel, people) if m != person.email]
    if deal is not None and (blocked := messaging.who_cannot_see(deal, recipients, people)):
        raise HTTPException(status_code=400, detail=f"{', '.join(blocked)} can't see this deal: send it to someone who covers its countries")
    message = DealMessage(channel=channel, sender=person.email, body=text, kind=body.kind, deal_id=deal.id if deal else None)
    db.add(message)
    title, _ = messaging.title(channel, person.email, people)
    if body.kind == "escalation" and deal is not None:
        deal.add_activity(person.email, "escalated", f"to {title}")
    if channel.startswith("dm:") or body.kind == "escalation":
        what = "Escalation" if body.kind == "escalation" else "Message"
        about = f" about #{deal.number} {deal.cedent} · {deal.name}" if deal else ""
        preview = text if len(text) <= 140 else text[:137] + "..."
        for r in recipients:
            db.add(Notification(recipient=r, kind="escalation" if body.kind == "escalation" else "message",
                                title=f"{what} from {person.name}{about}", body=preview,
                                link=f"/deals/messages?channel={channel}", deal_id=deal.id if deal else None))
    _mark_read(db, person.email, channel)
    db.commit()
    db.refresh(message)
    return to_out(db, message, people)


@router.post("/draft", response_model=DraftOut)
def draft_message(body: DraftRequest, db: Session = Depends(get_db)) -> DraftOut:
    """AI-drafted escalation or question about a deal, to a person or a channel. The sender reviews and sends it."""
    person = get_person(db, body.by)
    people = people_by_email(db)
    deal = db.get(Deal, body.deal_id)
    if deal is None or not access.can_see(person, deal):
        raise HTTPException(status_code=404, detail="Deal not found")
    channel = body.to if ":" in body.to else messaging.dm_channel(person.email, body.to)
    channel = _channel_for(db, person, channel, people)
    label, _ = messaging.title(channel, person.email, people)
    if channel.startswith("office:") or channel.startswith("team:"):
        label = f"the {label} channel"
    deadline = deal.offer_deadline if deal.status == "offer" and deal.offer_deadline else deal.quote_deadline
    reasons = "; ".join(dict.fromkeys(h["label"] for h in (deal.gate_result or {}).get("hits", [])))
    underwriter = people.get(deal.underwriter or "")
    facts = (f"DEAL #{deal.number}: {deal.cedent} · {deal.name}\n"
             f"Status: {deal.status.replace('_', ' ')}\n"
             f"Underwriter: {underwriter.name if underwriter else 'not assigned'}\n"
             f"Countries: {', '.join(COUNTRY_NAMES.get(c, c) for c in deal.countries)}\n"  # type: ignore[call-overload]
             f"Deadline: {deadline.isoformat() if deadline else 'none set'}\n"
             f"Triage reasons: {reasons or 'none'}\n"
             f"Setup: {knowledge.content_text(deal)}")
    model = llm.resolve_model(validate_model(body.model))
    user = f"SENDER: {person.name}\nRECIPIENT: {label}\nPURPOSE: {body.purpose}\n{facts}"
    try:
        text = llm.complete(DRAFT_PROMPT, user, model)
    except Exception:
        text = None
    if not text:
        when = f", deadline {deadline:%d %b %Y}" if deadline else ""
        ask = {"escalate": "It needs your attention now: can you help me move it forward?",
               "question": "Could you share the missing details so we can proceed?"}[body.purpose]
        text = f"Deal #{deal.number} {deal.cedent} · {deal.name} is {deal.status.replace('_', ' ')}{when}. {ask}"
        model = None
    return DraftOut(channel=channel, recipient_label=label, body=text.strip(),
                    kind="escalation" if body.purpose == "escalate" else "message", model=llm.model_name(model))
