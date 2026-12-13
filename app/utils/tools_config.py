tools= [
                {
                    "type": "function",
                    "function": {
                        "name": "Read",
                        "description": "Reads and returns the contents of a file.",
                        "parameters": {
                            "type":"object",
                            "properties": {
                                "file_path": {
                                    "type": "string",
                                    "description": "The path of the file to read.",
                                }
                            },
                            "required": ["file_path"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "Write",
                        "description": "Writes content to a file.",
                        "parameters": {
                            "type":"object",
                            "properties": {
                                "file_path": {
                                    "type": "string",
                                    "description": "The path of the file to write to.",
                                },
                                "content": {
                                    "type": "string",
                                    "description": "The content to be written in the file."
                                }
                            },
                            "required": ["file_path", "content"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "Bash",
                        "description": "Executes shell commands.",
                        "parameters": {
                            "type":"object",
                            "properties": {
                                "command": {
                                    "type": "string",
                                    "description": "Shell command to execute."
                                }
                            },
                            "required": ["command"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "Skill",
                        "description": "Load a skill's instructions into the conversation",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "name": { "type": "string", "description": "The name of the skill to use" },
                                "args": { "type": "string", "description": "Optional arguments for the skill" }
                                },
                            "required": ["name"],
                        }
                    }
                },
            ] 