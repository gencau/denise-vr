#include <iostream>
#include <denise/input.hpp>
#include <denise_nlu/scorer.hpp>

#include "logger/logger.h"

namespace
{
    static const std::string COMBINED_MODEL_PATH = "denise-vr/denise-nlu/artifacts/combined.nlu";
}

int main(int argc, char** pArgv)
{
    static deniseNlu::Scorer scorer; // we only need this once
    if (!scorer.load(COMBINED_MODEL_PATH))
    {
        // couldn't load model, exit
        logLine("Cannot load model: " + COMBINED_MODEL_PATH);
        exit(1);
    }

    std::string line;
    while (std::getline(std::cin, line))
    {
        auto intent = interpretUtterance(line);
        if (intent.has_value())
        {
            nlohmann::json& j = *intent;
            deniseNlu::Candidate candidate;

            if (!j.is_discarded() && j.is_object())
            {
                if (j["text"].is_string() &&
                    j["intent"].is_string() &&
                    j["phrase"].is_string() &&
                    j["start_byte"].is_number() &&
                    j["end_byte"].is_number())
                {
                    candidate.candidate = j["intent"].get_ref<const std::string&>();
                    candidate.text = j["text"].get_ref<const std::string&>();
                    candidate.phrase = j["phrase"].get_ref<const std::string&>();
                    candidate.startByte = j["start_byte"].get<int>();
                    candidate.endByte = j["end_byte"].get<int>();

                    const auto& results = scorer.score(candidate);
                    std::string score = results.score.has_value() ? std::to_string(results.score.value()) : "None";
                    logLine("Results for: " + std::string(candidate.text) + " version: " + results.version +
                            " score: " + score);
                }
            }
        }
        else
        {
            // Log a message
            logLine("No JSON returned, input was invalid!");
        }
        std::cout << std::endl;
    }
    return 1;
}