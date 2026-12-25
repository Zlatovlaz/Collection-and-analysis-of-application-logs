#include <curl/curl.h>

#include <chrono>
#include <csignal>
#include <exception>
#include <iostream>
#include <stdexcept>
#include <string>
#include <thread>
#include <utility>

#include "log_agent.hpp"

namespace {

volatile std::sig_atomic_t g_running = 1;

void HandleSignal(int) {
    g_running = 0;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc != 3 && argc != 4) {
        std::cerr << "usage: log-agent --config <path> [--once]\n";
        return 1;
    }

    if (std::string{argv[1]} != "--config" || (argc == 4 && std::string{argv[3]} != "--once")) {
        std::cerr << "usage: log-agent --config <path> [--once]\n";
        return 1;
    }

    if (curl_global_init(CURL_GLOBAL_DEFAULT) != CURLE_OK) {
        std::cerr << "cannot initialize libcurl\n";
        return 1;
    }

    int exit_code = 0;

    try {
        auto config = log_agent::LoadConfig(argv[2]);
        log_agent::Agent agent{config};

        if (argc == 4) {
            if (agent.ProcessOnce() == log_agent::ProcessResult::kRetryLater) {
                exit_code = 1;
            }
        } else {
            std::signal(SIGINT, HandleSignal);
            std::signal(SIGTERM, HandleSignal);

            while (g_running) {
                agent.ProcessOnce();

                if (g_running) {
                    std::this_thread::sleep_for(std::chrono::milliseconds{config.poll_interval_ms});
                }
            }
        }
    } catch (const std::exception& error) {
        std::cerr << "log-agent: " << error.what() << '\n';
        exit_code = 1;
    }

    curl_global_cleanup();

    return exit_code;
}
