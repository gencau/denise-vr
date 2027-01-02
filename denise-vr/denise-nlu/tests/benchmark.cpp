#include <denise_nlu/scorer.hpp>

#include <algorithm>
#include <chrono>
#include <iostream>
#include <iterator>
#include <sys/resource.h>
#include <vector>

using Clock = std::chrono::steady_clock;
using Microseconds = std::chrono::duration<double, std::micro>;

/// Measure one model per process so the peak memory includes only this run.
/// Exit codes 1–4 flag arguments, model loading, scoring and resource lookup.
int main(int argumentCount, char** arguments)
{
    if (argumentCount != 2)
    {
        return 1;
    }
    const auto modelPath = arguments[1];
    deniseNlu::Scorer scorer;
    const auto loadStart = Clock::now();
    if (!scorer.load(modelPath))
    {
        return 2;
    }
    const auto loadMicroseconds = Microseconds(Clock::now() - loadStart).count();

    // Each intent appears once per pass. The last two fields locate the
    // matched phrase in the normalized text, measured in UTF-8 bytes.
    const deniseNlu::Candidate workload[] =
    {
        {
            "sit down", "sit", "sit down", 0, 8
        },
        {
            "don't stand up", "stand", "stand up", 6, 14
        },
        {
            "could you follow me?", "follow", "follow me", 10, 19
        },
        {
            "i told him to come here", "come", "come here", 14, 23
        },
        {
            "say no", "no", "say no", 0, 6
        },
        {
            "please nod", "yes", "nod", 7, 10
        },
        {
            "should i dance?", "dance", "dance", 9, 14
        },
    };

    constexpr int measuredPasses = 2000;
    std::vector<double> durationsMicroseconds;
    durationsMicroseconds.reserve(measuredPasses * std::size(workload));
    for (int passNumber = 0; passNumber <= measuredPasses; ++passNumber)
    {
        for (const auto& match : workload)
        {
            const auto scoreStart = Clock::now();
            const auto result = scorer.score(match);
            const double elapsed = Microseconds(Clock::now() - scoreStart).count();
            if (!result.score)
            {
                return 3;
            }
            if (passNumber > 0) // Exclude the first pass to warm up the scorer.
            {
                durationsMicroseconds.push_back(elapsed);
            }
        }
    }

    // The sample count is divisible by 100. Convert each percentile rank
    // from a one-based position in the sorted samples to a zero-based index.
    std::sort(durationsMicroseconds.begin(), durationsMicroseconds.end());
    const auto sampleCount = durationsMicroseconds.size();
    const auto medianIndex = sampleCount / 2 - 1;
    const auto percentile95Index = sampleCount * 95 / 100 - 1;

    rusage processUsage;
    if (getrusage(RUSAGE_SELF, &processUsage) != 0)
    {
        return 4;
    }
    long long peak_process_bytes = processUsage.ru_maxrss;
#if defined(__linux__)
    // macOS reports peak resident memory in bytes. Linux uses KiB.
    peak_process_bytes *= 1024;
#endif
    std::cout << modelPath << " load_us=" << loadMicroseconds
              << " p50_us=" << durationsMicroseconds[medianIndex]
              << " p95_us=" << durationsMicroseconds[percentile95Index]
              << " peak_process_bytes=" << peak_process_bytes << '\n';
}
