-- Generated from backend/app/models.py by `make sql-project`. Do not edit by hand.
CREATE TABLE dbo.notifications (
	id UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
	recipient NVARCHAR(120) NOT NULL,
	kind NVARCHAR(30) NOT NULL,
	title NVARCHAR(max) NOT NULL,
	body NVARCHAR(max) NOT NULL DEFAULT '',
	link NVARCHAR(200) NULL,
	deal_id UNIQUEIDENTIFIER NULL,
	pricing_id UNIQUEIDENTIFIER NULL,
	read_at DATETIMEOFFSET NULL,
	created_at DATETIMEOFFSET NOT NULL DEFAULT sysdatetimeoffset(),
	CONSTRAINT [PK_notifications] PRIMARY KEY (id),
	CONSTRAINT [FK_notifications_deal_id] FOREIGN KEY(deal_id) REFERENCES dbo.deals (id) ON DELETE CASCADE,
	CONSTRAINT [FK_notifications_pricing_id] FOREIGN KEY(pricing_id) REFERENCES dbo.pricings (id)
)

GO

CREATE INDEX [IX_notifications_created_at] ON dbo.notifications (created_at)

GO

CREATE INDEX [IX_notifications_recipient] ON dbo.notifications (recipient);
