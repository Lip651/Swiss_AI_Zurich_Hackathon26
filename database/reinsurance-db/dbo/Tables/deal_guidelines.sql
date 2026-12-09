-- Generated from backend/app/models.py by `make sql-project`. Do not edit by hand.
CREATE TABLE dbo.deal_guidelines (
	ref_id NVARCHAR(80) NOT NULL,
	title NVARCHAR(max) NOT NULL,
	content NVARCHAR(max) NOT NULL,
	embedding VECTOR(1536) NULL,
	CONSTRAINT [PK_deal_guidelines] PRIMARY KEY (ref_id)
);
