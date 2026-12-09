-- Generated from backend/app/models.py by `make sql-project`. Do not edit by hand.
CREATE TABLE dbo.deal_files (
	id UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
	deal_id UNIQUEIDENTIFIER NOT NULL,
	filename NVARCHAR(255) NOT NULL,
	content_type NVARCHAR(120) NOT NULL,
	size INTEGER NOT NULL,
	kind NVARCHAR(20) NOT NULL,
	data VARBINARY(max) NULL,
	uploaded_by NVARCHAR(120) NOT NULL,
	created_at DATETIMEOFFSET NOT NULL DEFAULT sysdatetimeoffset(),
	CONSTRAINT [PK_deal_files] PRIMARY KEY (id),
	CONSTRAINT [FK_deal_files_deal_id] FOREIGN KEY(deal_id) REFERENCES dbo.deals (id) ON DELETE CASCADE
)

GO

CREATE INDEX [IX_deal_files_deal_id] ON dbo.deal_files (deal_id);
