-- Generated from backend/app/models.py by `make sql-project`. Do not edit by hand.
CREATE TABLE dbo.deal_programs (
	id UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
	deal_id UNIQUEIDENTIFIER NOT NULL,
	position INTEGER NOT NULL DEFAULT 1,
	name NVARCHAR(160) NOT NULL,
	lines NVARCHAR(max) NOT NULL DEFAULT '[]',
	CONSTRAINT [PK_deal_programs] PRIMARY KEY (id),
	CONSTRAINT [FK_deal_programs_deal_id] FOREIGN KEY(deal_id) REFERENCES dbo.deals (id) ON DELETE CASCADE
)

GO

CREATE INDEX [IX_deal_programs_deal_id] ON dbo.deal_programs (deal_id);
