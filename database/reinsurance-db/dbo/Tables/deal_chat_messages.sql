-- Generated from backend/app/models.py by `make sql-project`. Do not edit by hand.
CREATE TABLE dbo.deal_chat_messages (
	id UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
	deal_id UNIQUEIDENTIFIER NOT NULL,
	contract_id UNIQUEIDENTIFIER NOT NULL,
	author NVARCHAR(120) NOT NULL,
	body NVARCHAR(max) NOT NULL,
	created_at DATETIMEOFFSET NOT NULL DEFAULT sysdatetimeoffset(),
	CONSTRAINT [PK_deal_chat_messages] PRIMARY KEY (id),
	CONSTRAINT [FK_deal_chat_messages_deal_id] FOREIGN KEY(deal_id) REFERENCES dbo.deals (id) ON DELETE CASCADE
)

GO

CREATE INDEX [IX_deal_chat_messages_contract_id] ON dbo.deal_chat_messages (contract_id)

GO

CREATE INDEX [IX_deal_chat_messages_deal_id] ON dbo.deal_chat_messages (deal_id);
