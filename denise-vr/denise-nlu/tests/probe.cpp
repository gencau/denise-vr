// Test-only adapter between denise_nlu.verify and the native library.
#include <denise_nlu/scorer.hpp>

#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>

/// Score synthetic tab-separated requests from stdin with a single loaded model.
/// Each output line records an abstention or the values Python checks for parity.
/// Exit codes 1, 2 and 3 identify model, fixture and scoring failures respectively.
int main(int argumentCount, char** arguments)
{
    deniseNlu::Scorer scorer;
    if (argumentCount != 2 || !scorer.load(arguments[1]))
    {
        return 1;
    }

    // Preserve enough decimal digits to round-trip each double in Python.
    std::cout << std::setprecision(17);
    std::string inputLine;
    while (std::getline(std::cin, inputLine))
    {
        std::istringstream inputFields(inputLine);
        std::string utterance;
        std::string intentId;
        std::string matchedPhrase;
        std::size_t startByte;
        std::size_t endByte;
        if (!std::getline(inputFields, utterance, '\t') ||
            !std::getline(inputFields, intentId, '\t') ||
            !std::getline(inputFields, matchedPhrase, '\t') ||
            !(inputFields >> startByte >> endByte))
        {
            return 2;
        }

        const deniseNlu::Candidate match =
        {
            utterance, intentId, matchedPhrase, startByte, endByte
        };
        deniseNlu::Trace trace;
        const auto result = scorer.score(match, &trace);
        if (result.error == deniseNlu::Error::noFeatures)
        {
            std::cout << "abstain\n";
            continue;
        }
        if (!result.score)
        {
            return 3;
        }

        // Sparse index/weight pairs help distinguish a tokenization mismatch
        // from a difference in the final logistic regression calculation.
        std::cout << result.version << ' ' << trace.linear << ' ' << *result.score;
        for (const auto& [featureIndex, normalizedWeight] : trace.weights)
        {
            std::cout << ' ' << featureIndex << ':' << normalizedWeight;
        }
        std::cout << '\n';
    }
}
