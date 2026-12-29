-- What the writer could not supply for a mandatory request in the post (an example the cases lack,
-- a timeline, screening questions it cannot see): the operator adds it before sending. Never a price
-- or rate. Additive only.
ALTER TABLE proposals ADD COLUMN needs_input text;
