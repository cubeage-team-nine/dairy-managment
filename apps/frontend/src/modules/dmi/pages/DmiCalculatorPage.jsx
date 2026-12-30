import { useEffect, useState } from 'react'
import api from '../../../core/services/api'
import FeedComparison from '../components/FeedComparison'
import { AlertTriangle } from 'lucide-react'

import { useDmiCalculator } from '../dmi.hooks.js'
import DmiFormInputs from '../components/DmiFormInputs.jsx'
import DmiResultCard from '../components/DmiResultCard.jsx'
import DmiRationBreakdown from '../components/DmiRationBreakdown.jsx'
import DmiEmptyState from '../components/DmiEmptyState.jsx'

function DmiCalculatorPage() {

  const {
    inputs, snapshot, clear, error,
    setLiveWeight,
    setMilkYield,
    setMilkFat,
    setLactationStage,
    results,
    isCalculating,
    handleCalculate,
    handleReset,
    updateRoughageRatio,
  } = useDmiCalculator()

  const [animals, setAnimals] = useState([])
  const [history, setHistory] = useState([])
  const [loadError, setLoadError] = useState('')
  const [selection, setSelection] = useState({ animal_id: null, record_date: new Date().toLocaleDateString('sv-SE'), complete: false })
  useEffect(() => {
    let active = true
    Promise.all([api.get('/animals'), api.get('/dmi')]).then(([animals, history]) => {
      if (active) {
        setAnimals(animals.data.items)
        setHistory(history.data.items)
      }
    }).catch(() => { if (active) setLoadError('Could not load animals or recent calculations.') })
    return () => { active = false }
  }, [snapshot])
  const changeSource = patch => {
    clear()
    setSelection({ ...selection, complete: false, ...patch })
  }


  return (
    <div className="min-w-0 space-y-4 text-foreground">
      <header className="px-1 py-2">
        <h1 className="text-2xl font-bold tracking-tight text-foreground font-heading">
          Dry Matter Intake (DMI) Calculator
        </h1>
      </header>

      {/* ==============================================
          MAIN CONTENT AREA (Matched to 1200 Fill Canvas)
      =============================================== */}
      <section className="mx-auto w-full min-w-0 max-w-[1200px]">
        <div className="grid min-w-0 grid-cols-1 items-start gap-4 xl:grid-cols-2">
          
          {/* ==============================================
              LEFT CARD: CALCULATOR INPUTS
          =============================================== */}
          <fieldset disabled={isCalculating} className="min-w-0 space-y-4">
            <div className="space-y-3 rounded-xl border bg-card p-6 text-sm">
              <h2 className="font-semibold">Compare with recorded feed</h2>
              <label className="block">Animal
                <select name="animal_id" className="mt-1 block w-full rounded-md border p-2" value={selection.animal_id ?? ''}
                  onChange={e => { handleReset(); changeSource({ animal_id: e.target.value || null }) }}>
                  <option value="">Estimate only</option>
                  {animals.filter(a => a.status === 'ACTIVE').map(a => <option key={a.id} value={a.id}>{a.tag_number} / {a.animal_type}</option>)}
                </select>
              </label>
              <label className="block">Feed date
                <input name="record_date" type="date" className="mt-1 block w-full rounded-md border p-2" value={selection.record_date}
                  onChange={e => { handleReset(); changeSource({ record_date: e.target.value }) }} />
              </label>
              {selection.animal_id && <label className="flex gap-2">
                <input type="checkbox" checked={selection.complete} onChange={e => changeSource({ complete: e.target.checked })} />
                All feed for this animal and date has been logged
              </label>}
              {(error || loadError) && <p className="text-red-700" role="alert">{error || loadError}</p>}
            </div>
            <DmiFormInputs
              inputs={inputs}
              setLiveWeight={setLiveWeight}
              setMilkYield={setMilkYield}
              setMilkFat={setMilkFat}
              setLactationStage={setLactationStage}
              isCalculating={isCalculating}
              onSubmit={event => handleCalculate(event, selection)}
              onReset={() => { handleReset(); changeSource({ animal_id: null }) }}
            />
          </fieldset>

          {/* ==============================================
              RIGHT CARD: CALCULATION RESULTS
          =============================================== */}
          <div className="rounded-xl border border-border bg-card p-6 md:p-8 shadow-xs space-y-6">
            <div>
              <h2 className="text-lg font-bold text-foreground font-heading">Calculation Results</h2>
              <p className="mt-1 text-xs text-muted-foreground">
                Existing fat-corrected milk estimate. Logged feed may differ from actual consumption.
              </p>
            </div>

            {/* Loading Pulse State */}
            {isCalculating && (
              <div className="space-y-6 animate-pulse py-4">
                <div className="h-32 rounded-xl bg-primary-soft/60 flex flex-col justify-center p-6 space-y-3">
                  <div className="h-4 w-40 bg-primary/20 rounded" />
                  <div className="h-10 w-28 bg-primary/20 rounded" />
                </div>
                <div className="space-y-4">
                  <div className="h-4 w-48 bg-border/60 rounded" />
                  <div className="h-3 w-full bg-border/60 rounded" />
                  <div className="h-3 w-full bg-border/60 rounded" />
                </div>
              </div>
            )}

            {/* Empty State before Calculate is clicked */}
            {!results && !isCalculating && <DmiEmptyState />}

            {/* Results Displayed when available */}
            {results && !isCalculating && (
              <div className="space-y-6 transition-all duration-300 ease-out">
                <DmiResultCard dmi={results.dmi} bwPercent={results.bwPercent} />

                {snapshot && <FeedComparison calculation={snapshot} />}
                <DmiRationBreakdown
                  roughageKg={results.roughageKg}
                  roughagePct={results.roughagePct}
                  concentrateKg={results.concentrateKg}
                  concentratePct={results.concentratePct}
                  roughagePercent={inputs.roughagePercent}
                  onRatioChange={updateRoughageRatio}
                />

                {/* Disclaimer / Warning Footer Note */}
                <div className="pt-3 border-t border-border">
                  <div className="flex items-start gap-3 text-xs text-muted-foreground leading-relaxed">
                    <AlertTriangle className="h-4 w-4 shrink-0 text-muted-foreground mt-0.5" />
                    <p>
                      DMI may vary based on weather, water quality, feed digestibility, and overall physiological health of the cows.
                    </p>
                  </div>
                </div>
              </div>
            )}

          </div>

        </div>
        <section className="mt-6 space-y-2 rounded-xl border bg-card p-5">
          <h2 className="font-semibold">Recent calculations</h2>
          {history.map(row => <details key={row.id}>
            <summary className="cursor-pointer py-2 text-sm">{row.inputs.record_date} ? {animals.find(a => a.id === row.inputs.animal_id)?.tag_number || 'Estimate only'} ? {row.required} kg DM</summary>
            <FeedComparison calculation={row} />
          </details>)}
        </section>
      </section>
    </div>
  )
}

export default DmiCalculatorPage
