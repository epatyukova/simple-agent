\set ON_ERROR_STOP on
\getenv pw PAGILA_READER_PASSWORD

BEGIN;
\ir /opt/pagila/pagila-schema.sql
\ir /opt/pagila/pagila-data.sql

REVOKE ALL ON DATABASE pagila FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC;
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC;

CREATE ROLE pagila_reader LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE
    NOREPLICATION NOBYPASSRLS PASSWORD :'pw';
GRANT CONNECT ON DATABASE pagila TO pagila_reader;
GRANT USAGE ON SCHEMA public TO pagila_reader;
GRANT SELECT ON public.film, public.film_category, public.category, public.inventory,
    public.rental, public.customer, public.store, public.payment TO pagila_reader;
ALTER ROLE pagila_reader IN DATABASE pagila SET default_transaction_read_only TO on;
ALTER ROLE pagila_reader IN DATABASE pagila SET search_path TO pg_catalog, public, pg_temp;
COMMIT;
