// MongoDB Initialization Script for AI Digital Human System

// Switch to the digital_human database
db = db.getSiblingDB('digital_human');

// Create collections with validation
db.createCollection('sessions', {
  validator: {
    $jsonSchema: {
      bsonType: 'object',
      required: ['id', 'status', 'created_at'],
      properties: {
        id: {
          bsonType: 'string',
          description: 'Session ID - required'
        },
        user_id: {
          bsonType: ['string', 'null'],
          description: 'User ID'
        },
        status: {
          bsonType: 'string',
          enum: ['initializing', 'connecting', 'active', 'paused', 'interrupted', 'closing', 'closed', 'error'],
          description: 'Session status'
        },
        created_at: {
          bsonType: 'date',
          description: 'Creation timestamp'
        },
        updated_at: {
          bsonType: 'date',
          description: 'Last update timestamp'
        },
        started_at: {
          bsonType: ['date', 'null'],
          description: 'Session start timestamp'
        },
        ended_at: {
          bsonType: ['date', 'null'],
          description: 'Session end timestamp'
        }
      }
    }
  }
});

db.createCollection('users', {
  validator: {
    $jsonSchema: {
      bsonType: 'object',
      required: ['id', 'created_at'],
      properties: {
        id: {
          bsonType: 'string',
          description: 'User ID - required'
        },
        username: {
          bsonType: ['string', 'null'],
          description: 'Username'
        },
        email: {
          bsonType: ['string', 'null'],
          description: 'Email address'
        },
        role: {
          bsonType: 'string',
          enum: ['guest', 'user', 'premium', 'admin'],
          description: 'User role'
        },
        created_at: {
          bsonType: 'date',
          description: 'Creation timestamp'
        }
      }
    }
  }
});

db.createCollection('messages', {
  validator: {
    $jsonSchema: {
      bsonType: 'object',
      required: ['id', 'session_id', 'role', 'content', 'created_at'],
      properties: {
        id: {
          bsonType: 'string',
          description: 'Message ID'
        },
        session_id: {
          bsonType: 'string',
          description: 'Session ID'
        },
        role: {
          bsonType: 'string',
          enum: ['user', 'assistant', 'system'],
          description: 'Message role'
        },
        content: {
          bsonType: 'string',
          description: 'Message content'
        },
        created_at: {
          bsonType: 'date',
          description: 'Creation timestamp'
        }
      }
    }
  }
});

// Create indexes
db.sessions.createIndex({ 'id': 1 }, { unique: true });
db.sessions.createIndex({ 'user_id': 1 });
db.sessions.createIndex({ 'status': 1 });
db.sessions.createIndex({ 'created_at': 1 });
db.sessions.createIndex({ 'last_activity_at': 1 });

db.users.createIndex({ 'id': 1 }, { unique: true });
db.users.createIndex({ 'email': 1 }, { sparse: true });
db.users.createIndex({ 'created_at': 1 });

db.messages.createIndex({ 'id': 1 }, { unique: true });
db.messages.createIndex({ 'session_id': 1 });
db.messages.createIndex({ 'created_at': 1 });

// Create TTL index for auto-cleanup of old sessions (30 days)
db.sessions.createIndex(
  { 'ended_at': 1 },
  { expireAfterSeconds: 2592000, partialFilterExpression: { 'status': 'closed' } }
);

print('MongoDB initialization completed for digital_human database');
