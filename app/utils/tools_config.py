tools = [
    {
        "type": "function",
        "function": {
            "name": "Read",
            "description": "Reads and returns the contents of a file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "The path of the file to read.",
                    }
                },
                "required": ["file_path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "Write",
            "description": "Writes content to a file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "The path of the file to write to.",
                    },
                    "content": {
                        "type": "string",
                        "description": "The content to be written in the file.",
                    },
                },
                "required": ["file_path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "Bash",
            "description": "Executes shell commands.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "Shell command to execute.",
                    }
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "Skill",
            "description": "Load a skill's instructions into the conversation",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "The name of the skill to use",
                    },
                    "args": {
                        "type": "string",
                        "description": "Optional arguments for the skill",
                    },
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "Edit",
            "description": """
Edits an existing file using exact string matching.
Supports replacing, inserting before or after an existing string,
and deleting content by replacing it with an empty string.
The old_string must uniquely identify the edit location.
""",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "Path of the file to edit."
                    },
                    "old_string": {
                        "type": "string",
                        "description": "Existing code used to locate the edit position. Must match exactly and uniquely."
                    },
                    "new_string": {
                        "type": "string",
                        "description": "New code to insert or replace the matched content with."
                    },
                    "operation": {
                        "type": "string",
                        "enum": ["replace", "insert_before", "insert_after"],
                        "description": "replace: replace old_string; insert_before: insert new_string before old_string; insert_after: insert new_string after old_string."
                    }
                },
                "required": [
                    "file_path",
                    "old_string",
                    "new_string",
                    "operation"
                ],
                "additionalProperties": False
            }
        }
    },
]
