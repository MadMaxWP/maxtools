CREATE TABLE mt_oauth_users (
    username VARCHAR(255) NOT NULL PRIMARY KEY,
    first_login DATETIME NOT NULL,
    last_login DATETIME NOT NULL
);
