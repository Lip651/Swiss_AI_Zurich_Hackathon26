-- Generated from backend/app/models.py by `make sql-project`. Do not edit by hand.
CREATE TABLE dbo.deal_message_reads (
	person NVARCHAR(120) NOT NULL,
	channel NVARCHAR(300) NOT NULL,
	read_at DATETIMEOFFSET NOT NULL DEFAULT sysdatetimeoffset(),
	CONSTRAINT [PK_deal_message_reads] PRIMARY KEY (person, channel)
);
