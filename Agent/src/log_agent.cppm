module;

#include <curl/curl.h>

#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <limits>
#include <nlohmann/json.hpp>
#include <stdexcept>
#include <string>
#include <thread>
#include <utility>
#include <vector>

export module log_agent;

export namespace log_agent {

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

}  // namespace log_agent

namespace log_agent {

namespace {

using nlohmann::json;

// A batch holds up to 1000 events, and a fully-rejected batch makes the
// Server answer with up to 1000 rejected items (~100 KiB worst case).
// The response cap must stay well above that, otherwise the write
// callback aborts the transfer and the same batch is retried forever.
constexpr std::size_t kMaxResponseBytes = 1024 * 1024;

std::size_t ReadResponse(char* data, std::size_t size, std::size_t count, void* context) {
    auto* response = static_cast<std::string*>(context);

    if (size != 0 && count > std::numeric_limits<std::size_t>::max() / size) {
        return 0;
    }

    const std::size_t bytes = size * count;
    if (response->size() > kMaxResponseBytes || bytes > kMaxResponseBytes - response->size()) {
        return 0;
    }

    response->append(data, bytes);

    return bytes;
}

void ValidateUrl(const std::string& address, bool& local_http) {
    CURLU* url = curl_url();
    if (!url) {
        throw std::runtime_error("cannot validate server URL");
    }

    const CURLUcode result = curl_url_set(url, CURLUPART_URL, address.c_str(), CURLU_DISALLOW_USER);

    char* scheme = nullptr;
    char* host = nullptr;

    if (result != CURLUE_OK || curl_url_get(url, CURLUPART_SCHEME, &scheme, 0) != CURLUE_OK ||
        curl_url_get(url, CURLUPART_HOST, &host, 0) != CURLUE_OK) {
        curl_free(scheme);
        curl_free(host);
        curl_url_cleanup(url);
        throw std::runtime_error("invalid server URL");
    }

    const std::string scheme_text{scheme};
    const std::string host_text{host};

    curl_free(scheme);
    curl_free(host);
    curl_url_cleanup(url);

    if (scheme_text != "http" && scheme_text != "https") {
        throw std::runtime_error("server URL must use HTTP or HTTPS");
    }

    const bool loopback = host_text == "localhost" || host_text == "127.0.0.1" ||
                          host_text == "::1" || host_text == "[::1]";
    if (scheme_text == "http" && !loopback) {
        throw std::runtime_error("remote server must use HTTPS");
    }

    local_http = scheme_text == "http";
}

// Basic ISO-8601 shape check ("YYYY-MM-DDTHH:MM:SS..."): the Server parses
// the timestamp strictly, so catch obvious junk (e.g. "not-a-date") here
// instead of sending events the Server will only reject.
bool LooksLikeIsoTimestamp(const std::string& value) {
    if (value.size() < 19 || value.size() > 64) {
        return false;
    }
    const auto digit = [&value](std::size_t i) { return value[i] >= '0' && value[i] <= '9'; };
    for (std::size_t i : {0u, 1u, 2u, 3u, 5u, 6u, 8u, 9u, 11u, 12u, 14u, 15u, 17u, 18u}) {
        if (!digit(i)) {
            return false;
        }
    }
    return value[4] == '-' && value[7] == '-' && value[10] == 'T' && value[13] == ':' &&
           value[16] == ':';
}

bool SameFile(const std::string& left, const std::string& right) {
    const auto first = std::filesystem::absolute(left).lexically_normal();
    const auto second = std::filesystem::absolute(right).lexically_normal();

    if (first == second) {
        return true;
    }

    std::error_code error;

    return std::filesystem::equivalent(first, second, error) && !error;
}

}  // namespace

Config LoadConfig(const std::string& path) {
    std::ifstream input{path};
    if (!input) {
        throw std::runtime_error("cannot open config: " + path);
    }

    json data;
    input >> data;

    if (!data.is_object()) {
        throw std::runtime_error("config must be a JSON object");
    }

    Config config;
    config.input_file = data.at("input_file").get<std::string>();
    config.server_url = data.at("server_url").get<std::string>();
    config.source_id = data.at("source_id").get<std::string>();
    config.state_file = data.at("state_file").get<std::string>();
    config.log_file = data.at("log_file").get<std::string>();

    config.poll_interval_ms = data.value("poll_interval_ms", 1000);
    config.max_batch_events = data.value("max_batch_events", std::size_t{10});
    config.max_line_bytes = data.value("max_line_bytes", std::size_t{65536});
    config.retry_max_attempts = data.value("retry_max_attempts", 3);

    if (config.input_file.empty() || config.source_id.empty() || config.source_id.size() > 64 ||
        config.state_file.empty() || config.log_file.empty() || config.server_url.empty() || config.poll_interval_ms <= 0 ||
        config.max_batch_events == 0 || config.max_batch_events > 1000 ||
        config.max_line_bytes == 0 || config.max_line_bytes > 1048576 ||
        config.retry_max_attempts <= 0 || config.retry_max_attempts > 10) {
        throw std::runtime_error("invalid config value");
    }
    if (SameFile(config.input_file, config.state_file) ||
        SameFile(config.input_file, config.log_file) ||
        SameFile(config.state_file, config.log_file)) {
        throw std::runtime_error("input, state and log files must be different");
    }

    ValidateUrl(config.server_url, config.local_http);

    const auto env_name = data.value("token_env", std::string{"LOG_AGENT_TOKEN"});
    const char* token = std::getenv(env_name.c_str());
    if (!token || *token == '\0') {
        throw std::runtime_error("token environment variable is missing");
    }

    config.token = token;
    if (config.token.find_first_of("\r\n") != std::string::npos) {
        throw std::runtime_error("token contains a line break");
    }

    return config;
}

Agent::Agent(Config config) : config_(std::move(config)), offset_(LoadCheckpoint()) {
}

bool Agent::ValidateEvent(const json& event) const {
    if (!event.is_object()) {
        return false;
    }

    for (const char* name : {"timestamp", "app", "level", "message"}) {
        if (!event.contains(name) || !event.at(name).is_string()) {
            return false;
        }
    }

    // Length limits mirror the Server validation (docs/api.md) so the
    // agent filters out most events the Server would reject anyway.
    const auto& timestamp = event.at("timestamp").get_ref<const std::string&>();
    const auto& app = event.at("app").get_ref<const std::string&>();
    if (!LooksLikeIsoTimestamp(timestamp) || app.empty() || app.size() > 100) {
        return false;
    }

    const auto& level = event.at("level").get_ref<const std::string&>();
    if (level != "INFO" && level != "WARN" && level != "ERROR") {
        return false;
    }
    if (event.contains("code")) {
        if (!event.at("code").is_string()) {
            return false;
        }
        // The Server requires a non-empty code of at most 100 chars
        // whenever the field is present; mirror that locally.
        const auto& code = event.at("code").get_ref<const std::string&>();
        if (code.empty() || code.size() > 100) {
            return false;
        }
    }

    return level != "ERROR" ||
           (event.contains("code") && !event.at("code").get_ref<const std::string&>().empty());
}

void Agent::WriteLog(const std::string& message, long long offset) const {
    std::ofstream output{config_.log_file, std::ios::app};
    if (!output) {
        throw std::runtime_error("cannot open log file");
    }

    output << "offset=" << offset << " " << message << '\n';
    output.flush();
    if (!output) {
        throw std::runtime_error("cannot write or flush log file");
    }

    output.close();
    if (!output) {
        throw std::runtime_error("cannot close log file");
    }
}

long long Agent::LoadCheckpoint() const {
    std::ifstream input{config_.state_file};
    if (!input) {
        if (std::filesystem::exists(config_.state_file)) {
            throw std::runtime_error("cannot open checkpoint");
        }

        return 0;
    }

    long long offset{};
    if (!(input >> offset) || offset < 0) {
        throw std::runtime_error("invalid checkpoint");
    }

    char extra{};
    if ((input >> extra) || !input.eof()) {
        throw std::runtime_error("invalid checkpoint suffix");
    }

    return offset;
}

void Agent::SaveCheckpoint(long long offset) const {
    // Write to a sibling temp file and rename over the checkpoint, so a
    // crash/power loss mid-write can never leave a truncated or empty
    // state file behind (which LoadCheckpoint would reject or, worse,
    // misread). rename(2) within one directory is atomic on POSIX.
    const std::string tmp_file = config_.state_file + ".tmp";
    {
        std::ofstream output{tmp_file, std::ios::trunc};
        if (!output) {
            throw std::runtime_error("cannot open checkpoint for writing");
        }

        output << offset << '\n';
        output.flush();
        if (!output) {
            throw std::runtime_error("cannot flush checkpoint");
        }
        output.close();
        if (!output) {
            throw std::runtime_error("cannot close checkpoint");
        }
    }

    std::error_code error;
    std::filesystem::rename(tmp_file, config_.state_file, error);
    if (error) {
        throw std::runtime_error("cannot replace checkpoint: " + error.message());
    }
}

bool Agent::SendBatch(const std::vector<json>& events) {
    const std::string body = json{{"source_id", config_.source_id}, {"events", events}}.dump();

    for (int attempt = 1; attempt <= config_.retry_max_attempts; ++attempt) {
        CURL* curl = curl_easy_init();
        if (!curl) {
            throw std::runtime_error("cannot initialize HTTP request");
        }

        const std::string authorization = "Authorization: Bearer " + config_.token;
        curl_slist* headers = curl_slist_append(nullptr, authorization.c_str());
        if (!headers) {
            curl_easy_cleanup(curl);
            throw std::runtime_error("cannot allocate HTTP headers");
        }

        curl_slist* next = curl_slist_append(headers, "Content-Type: application/json");
        if (!next) {
            curl_slist_free_all(headers);
            curl_easy_cleanup(curl);
            throw std::runtime_error("cannot allocate HTTP headers");
        }

        headers = next;

        std::string response;
        curl_easy_setopt(curl, CURLOPT_URL, config_.server_url.c_str());
        curl_easy_setopt(curl, CURLOPT_HTTPHEADER, headers);
        curl_easy_setopt(curl, CURLOPT_POST, 1L);
        curl_easy_setopt(curl, CURLOPT_POSTFIELDS, body.data());
        curl_easy_setopt(curl, CURLOPT_POSTFIELDSIZE_LARGE, static_cast<curl_off_t>(body.size()));

        curl_easy_setopt(curl, CURLOPT_CONNECTTIMEOUT_MS, 3000L);
        curl_easy_setopt(curl, CURLOPT_TIMEOUT_MS, 10000L);
        curl_easy_setopt(curl, CURLOPT_FOLLOWLOCATION, 0L);
        curl_easy_setopt(curl, CURLOPT_SSL_VERIFYPEER, 1L);
        curl_easy_setopt(curl, CURLOPT_SSL_VERIFYHOST, 2L);
        curl_easy_setopt(curl, CURLOPT_PROTOCOLS_STR, "http,https");

        curl_easy_setopt(curl, CURLOPT_WRITEFUNCTION, ReadResponse);
        curl_easy_setopt(curl, CURLOPT_WRITEDATA, &response);

        if (config_.local_http) {
            curl_easy_setopt(curl, CURLOPT_PROXY, "");
        }

        const CURLcode result = curl_easy_perform(curl);

        long status{};
        curl_easy_getinfo(curl, CURLINFO_RESPONSE_CODE, &status);

        curl_slist_free_all(headers);
        curl_easy_cleanup(curl);

        if (result == CURLE_OK && status == 200) {
            const json answer = json::parse(response, nullptr, false);

            // Partial acceptance is normal per the contract: the Server
            // answers 200 {"accepted": N, "rejected": [...]} where the
            // remainder was rejected by validation. Such a batch counts
            // as processed: log every rejection to the local journal
            // (WriteLog flushes and throws on failure, and the throw
            // happens before the caller saves the checkpoint), allow the
            // caller to advance the checkpoint past the whole batch, and
            // never crash the process over it.
            const bool has_accepted =
                answer.is_object() && answer.contains("accepted") &&
                (answer.at("accepted").is_number_unsigned() ||
                 (answer.at("accepted").is_number_integer() &&
                  answer.at("accepted").get<std::int64_t>() >= 0));
            if (!has_accepted) {
                WriteLog("HTTP 200 with unexpected body", offset_);
                return false;  // retry later; checkpoint is not advanced
            }

            if (answer.contains("rejected") && answer.at("rejected").is_array()) {
                for (const auto& rejected : answer.at("rejected")) {
                    WriteLog("server rejected event: " + rejected.dump(), offset_);
                }
            }

            return true;
        }

        const bool retry = result != CURLE_OK || status == 408 || status == 429 ||
                           (status >= 500 && status <= 599);

        if (!retry) {
            WriteLog("HTTP fatal status=" + std::to_string(status), offset_);
            throw std::runtime_error("server rejected the batch, HTTP " + std::to_string(status));
        }

        WriteLog("HTTP attempt failed, status=" + std::to_string(status), offset_);

        if (attempt < config_.retry_max_attempts) {
            std::this_thread::sleep_for(std::chrono::milliseconds{500});
        }
    }

    return false;
}

ProcessResult Agent::ProcessOnce() {
    std::ifstream input{config_.input_file, std::ios::binary};
    if (!input) {
        throw std::runtime_error("cannot open input file");
    }

    const auto file_size = std::filesystem::file_size(config_.input_file);
    if (offset_ > static_cast<long long>(file_size)) {
        throw std::runtime_error("input file is shorter than checkpoint");
    }

    input.seekg(offset_);
    if (!input) {
        throw std::runtime_error("cannot seek input file");
    }

    long long next_offset = offset_;
    std::vector<json> events;

    while (events.size() < config_.max_batch_events) {
        const long long line_start = next_offset;
        std::string line;
        bool oversized = false;
        bool complete = false;

        for (int current; (current = input.get()) != std::char_traits<char>::eof();) {
            ++next_offset;

            if (current == '\n') {
                complete = true;
                break;
            }

            if (line.size() < config_.max_line_bytes) {
                line.push_back(static_cast<char>(current));
            } else {
                oversized = true;
            }
        }

        if (!complete) {
            next_offset = line_start;
            break;
        }
        if (oversized) {
            WriteLog("line exceeds max_line_bytes", line_start);
            continue;
        }

        if (!line.empty() && line.back() == '\r') {
            line.pop_back();
        }

        const json event = json::parse(line, nullptr, false);
        if (event.is_discarded() || !ValidateEvent(event)) {
            WriteLog("invalid JSONL event", line_start);
            continue;
        }

        events.push_back(event);
    }

    if (input.bad()) {
        throw std::runtime_error("input read failed");
    }

    if (events.empty()) {
        if (next_offset > offset_) {
            SaveCheckpoint(next_offset);
            offset_ = next_offset;
            return ProcessResult::kProcessed;
        }

        return ProcessResult::kIdle;
    }

    if (!SendBatch(events)) {
        return ProcessResult::kRetryLater;
    }

    SaveCheckpoint(next_offset);
    offset_ = next_offset;

    return ProcessResult::kProcessed;
}

}  // namespace log_agent
