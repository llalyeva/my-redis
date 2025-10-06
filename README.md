#  MiniRedis — A Lightweight Redis-like Server in Python

MiniRedis is a simple Redis-like in-memory key-value database implemented in Python.  
It supports basic Redis commands (`PING`, `ECHO`, `SET`, `GET`, `KEYS`, `CONFIG GET`)  
and can read data from an existing Redis **RDB (dump.rdb)** file.

---

##  Features

 **RESP protocol parsing** — handles Redis Serialization Protocol (RESP) requests  
 **Basic commands** — `PING`, `ECHO`, `SET`, `GET`, `KEYS`, `CONFIG GET`  
 **RDB import** — automatically loads keys and values from an RDB dump  
 **Expiration support** — supports `SET key value PX <ms>` for millisecond-based expiry  
 **Threaded client handling** — each connection runs in a separate thread  
 **Configurable directory and RDB filename** via command-line arguments  

---

##  Installation

Requires **Python 3.9+**.

```bash
git clone https://github.com/llalyeva/my-redis.git
```

You don’t need any external libraries — everything uses Python’s standard library.

##  Usage

### Run the server

```bash
python main.py --dir /path/to/dir --dbfilename dump.rdb
```

Default values:

- --dir → /tmp

- --dbfilename → dump.rdb

### Example

```bash
python main.py --dir ./data --dbfilename dump.rdb
```

Output:

```pgsql
Starting Redis-like server on localhost:6379...
[INFO] RDB header: b'REDIS0011'
[DEBUG] expiry_ms - 1720000000000
[DEBUG] Loaded key: grape = strawberry
```

##  Supported Commands

###  PING

Responds with `PONG`.

```bash
> PING
< +PONG
```

###  ECHO

Echoes the provided string.

```bash
> ECHO hello
< $5
hello
```

###  SET

Stores a key-value pair in memory.
Supports PX for expiration in milliseconds.

```bash
> SET foo bar
< +OK

> SET temp value PX 5000
< +OK
```

###  GET

Retrieves the value by key.

```bash
> GET foo
< $3
bar
```

If the key doesn’t exist or is expired:

```bash
> GET temp
< $-1
```

###  KEYS

Returns all keys.

```bash
> KEYS *
< *2
$3
foo
$4
temp
```

###  CONFIG GET

Returns server configuration values (dir, db_filename).

```bash
> CONFIG GET dir
< *2
$3
dir
$5
/tmp
```

##  How It Works
1. `RESPParser`

Parses incoming bytes into a list of command arguments.

Example:

```
*2
$4
ECHO
$5
hello
```

→ Parsed as `["ECHO", "hello"]`

2. `CommandHandler`

Maintains `kv_store dictionary → { key: (value, expiretime_ms) }`

Handles command logic and expiration timers

Imports keys from an RDB file if available

3. `RedisClientHandler`

Each client runs in its own thread:

Reads incoming data

Parses with `RESPParser`

Sends back command response

4. `RedisServer`

Listens on port 6379 by default and spawns handler threads per client.

###  Example RDB Import Log

When starting with a valid dump.rdb:

```
[INFO] RDB header: b'REDIS0011'
[DEBUG] expiry_ms - 1720000000000
[DEBUG] Loaded key: grape = strawberry
```

Keys are stored with optional expiration timestamps (in milliseconds).

###  Example Interaction (via redis-cli)

You can even test it with the real Redis CLI:

```
redis-cli -p 6379
```

Then try:

```
127.0.0.1:6379> PING
PONG
127.0.0.1:6379> SET mykey hello PX 10000
OK
127.0.0.1:6379> GET mykey
"hello"
127.0.0.1:6379> CONFIG GET dir
1) "dir"
2) "/tmp"
```



##  Notes

This project is a learning implementation of a Redis-compatible server.
It focuses on:

- Understanding RESP parsing

- Socket and threading basics

- Handling RDB format at a minimal level

- Implementing TTL logic

**Not production-ready — intended for educational purposes.**


