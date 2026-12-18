CREATE TABLE document_files (
	document_id INTEGER NOT NULL, 
	filename VARCHAR NOT NULL, 
	content_type VARCHAR NOT NULL, 
	content_base64 TEXT NOT NULL, 
	sha256 VARCHAR NOT NULL, 
	PRIMARY KEY (document_id), 
	FOREIGN KEY(document_id) REFERENCES documents (id)
);

ALTER TABLE public.document_files ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.document_files FROM anon, authenticated;

CREATE TABLE work_categories (
	id SERIAL NOT NULL, 
	project_id VARCHAR NOT NULL, 
	name VARCHAR NOT NULL, 
	quoted_amount FLOAT NOT NULL, 
	specifications TEXT NOT NULL, 
	payment_breakdown TEXT NOT NULL, 
	completion INTEGER NOT NULL, 
	notes TEXT NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (project_id, name), 
	CHECK (completion >= 0 AND completion <= 100), 
	CHECK (quoted_amount > 0), 
	FOREIGN KEY(project_id) REFERENCES projects (id)
);

CREATE INDEX ix_work_categories_project_id ON work_categories (project_id);

ALTER TABLE public.work_categories ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.work_categories FROM anon, authenticated;

CREATE TABLE work_category_updates (
	id SERIAL NOT NULL, 
	category_id INTEGER NOT NULL, 
	previous_completion INTEGER NOT NULL, 
	completion INTEGER NOT NULL, 
	notes TEXT NOT NULL, 
	updated_by VARCHAR NOT NULL, 
	update_date TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(category_id) REFERENCES work_categories (id)
);

CREATE INDEX ix_work_category_updates_category_id ON work_category_updates (category_id);

ALTER TABLE public.work_category_updates ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.work_category_updates FROM anon, authenticated;
