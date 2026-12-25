
#pragma once

#include <nlohmann/json.hpp>

#include <cstddef>
#include <string>
#include <vector>

namespace log_agent {

struct Config {
    std::string input_file;
    std::string server_url;
    std::string token;
    std::string source_id;
    std::string state_file;
    std::string log_file;

    int poll_interval_ms{1000};
    std::size_t max_batch_events{10};
    std::size_t max_line_bytes{65536};
    int retry_max_attempts{3};
    bool local_http{false};
};

Config LoadConfig(const std::string& path);

enum class ProcessResult {
    kIdle,
    kProcessed,
    kRetryLater,
};

class Agent {
public:
    explicit Agent(Config config);

    ProcessResult ProcessOnce();

private:
    bool ValidateEvent(const nlohmann::json& event) const;
    bool SendBatch(const std::vector<nlohmann::json>& events);

    void WriteLog(const std::string& message, long long offset) const;

    long long LoadCheckpoint() const;
    void SaveCheckpoint(long long offset) const;

    Config config_;
    long long offset_{};
};

}
