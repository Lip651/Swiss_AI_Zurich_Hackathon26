-- Generated from backend/app/models.py by `make sql-project`. Do not edit by hand.
CREATE TABLE dbo.deal_messages (
	id UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
	channel NVARCHAR(300) NOT NULL,
	sender NVARCHAR(120) NOT NULL,
	body NVARCHAR(max) NOT NULL,
	kind NVARCHAR(20) NOT NULL DEFAULT 'message',
	deal_id UNIQUEIDENTIFIER NULL,
	created_at DATETIMEOFFSET NOT NULL DEFAULT sysdatetimeoffset(),
	CONSTRAINT [PK_deal_messages] PRIMARY KEY (id),
	CONSTRAINT [FK_deal_messages_deal_id] FOREIGN KEY(deal_id) REFERENCES dbo.deals (id) ON DELETE SET NULL
)

GO

CREATE INDEX [IX_deal_messages_channel] ON dbo.deal_messages (channel)

GO

CREATE INDEX [IX_deal_messages_created_at] ON dbo.deal_messages (created_at)

GO

CREATE INDEX [IX_deal_messages_deal_id] ON dbo.deal_messages (deal_id);
